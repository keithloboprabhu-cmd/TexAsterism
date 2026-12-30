"""Texas geography: ZIP and city centroids, county, CBSA and Wildcatter metro keys.

Privacy rule (SPEC §Location): we never geocode a street address. A company is placed
at the centroid of its ZIP Code Tabulation Area (or its city when the ZIP is unknown),
so nothing on the site is more precise than ZIP level.

Sources (all U.S. Census Bureau, public domain):
  * 2024 Gazetteer files (ZCTA, place, county centroids)
  * 2020 ZCTA-to-county relationship file
  * July 2023 CBSA delineation file (list1_2023.xlsx)
  * Vintage 2024 Population Estimates, county totals (POPESTIMATE2024, July 1 2024)
"""
from __future__ import annotations

import io
import json
import math
import re
import zipfile
from functools import lru_cache

import pandas as pd

from . import config
from .fetch import Fetcher

CENSUS = "https://www2.census.gov"
URLS = {
    "zcta": f"{CENSUS}/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_Gaz_zcta_national.zip",
    "place": f"{CENSUS}/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_Gaz_place_national.zip",
    "county": f"{CENSUS}/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_Gaz_counties_national.zip",
    "zcta_county": f"{CENSUS}/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt",
    "cbsa": f"{CENSUS}/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx",
    "pop": f"{CENSUS}/programs-surveys/popest/datasets/2020-2024/counties/totals/co-est2024-alldata.csv",
}

# Wildcatter metro key -> (display name, short label, CBSA codes). Order = display order.
METROS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "austin": ("Austin", "AUS", ("12420",)),
    "dfw": ("Dallas–Fort Worth", "DFW", ("19100",)),
    "houston": ("Houston", "HOU", ("26420",)),
    "san-antonio": ("San Antonio", "SAT", ("41700",)),
    "el-paso": ("El Paso", "ELP", ("21340",)),
    "rgv": ("Rio Grande Valley", "RGV", ("32580", "15180")),
    "college-station": ("College Station–Bryan", "BCS", ("17780",)),
    "lubbock": ("Lubbock", "LBB", ("31180",)),
    "waco": ("Waco", "ACT", ("47380",)),
    "permian": ("Midland–Odessa", "MAF", ("33260", "36220")),
    "corpus-christi": ("Corpus Christi", "CRP", ("18580",)),
    "killeen-temple": ("Killeen–Temple", "GRK", ("28660",)),
    "east-texas": ("Tyler–Longview", "TYR", ("46340", "30980")),
    "amarillo": ("Amarillo", "AMA", ("11100",)),
    "beaumont": ("Beaumont–Port Arthur", "BPT", ("13140",)),
    "laredo": ("Laredo", "LRD", ("29700",)),
    "abilene": ("Abilene", "ABI", ("10180",)),
    "rest-of-texas": ("Rest of Texas", "TX", ()),
}
CBSA_TO_METRO = {c: k for k, (_, _, codes) in METROS.items() for c in codes}

ZIP_FILE = config.EXTRACTS / "geo_zip_tx.parquet"
PLACE_FILE = config.EXTRACTS / "geo_place_tx.parquet"
METRO_FILE = config.EXTRACTS / "geo_metros.json"
US_PLACE_FILE = config.EXTRACTS / "geo_place_us.parquet"

# Investor regions used by Capital Flow. Texas investors are split by metro instead.
BAY_AREA = {"san francisco", "san francisco bay area", "palo alto", "menlo park", "mountain view", "san mateo", "redwood city", "oakland",
            "san jose", "sunnyvale", "berkeley", "burlingame", "los altos", "woodside", "santa clara", "cupertino",
            "emeryville", "south san francisco", "sausalito", "mill valley", "san carlos", "atherton", "portola valley",
            "los gatos", "foster city", "san rafael", "walnut creek", "larkspur", "tiburon", "campbell", "milpitas",
            "fremont", "pleasanton", "san bruno", "half moon bay", "corte madera", "stanford", "saratoga"}
STATE_REGION = {
    "CA": "Other California", "NY": "New York", "MA": "Boston",
    "CT": "Other Northeast", "NJ": "Other Northeast", "PA": "Other Northeast", "RI": "Other Northeast",
    "NH": "Other Northeast", "VT": "Other Northeast", "ME": "Other Northeast",
    "DC": "Mid-Atlantic & DC", "MD": "Mid-Atlantic & DC", "VA": "Mid-Atlantic & DC", "DE": "Mid-Atlantic & DC", "WV": "Mid-Atlantic & DC",
    "FL": "Southeast", "GA": "Southeast", "NC": "Southeast", "SC": "Southeast", "TN": "Southeast", "AL": "Southeast",
    "MS": "Southeast", "LA": "Southeast", "KY": "Southeast", "AR": "Southeast", "PR": "Southeast",
    "IL": "Midwest", "OH": "Midwest", "MI": "Midwest", "MN": "Midwest", "WI": "Midwest", "IN": "Midwest", "MO": "Midwest",
    "IA": "Midwest", "KS": "Midwest", "NE": "Midwest", "ND": "Midwest", "SD": "Midwest",
    "CO": "Mountain West", "UT": "Mountain West", "ID": "Mountain West", "MT": "Mountain West", "WY": "Mountain West", "NV": "Mountain West",
    "WA": "Pacific Northwest", "OR": "Pacific Northwest", "AK": "Pacific Northwest", "HI": "Pacific Northwest",
    "AZ": "Southwest (non-TX)", "NM": "Southwest (non-TX)", "OK": "Southwest (non-TX)",
}
REGION_ORDER = ["Texas", "Bay Area", "Other California", "New York", "Boston", "Other Northeast", "Mid-Atlantic & DC",
                "Southeast", "Midwest", "Mountain West", "Pacific Northwest", "Southwest (non-TX)", "International", "Unknown"]


def region_of(city: str | None, state: str | None, country: str | None = None) -> str:
    c = (country or "").strip().upper()
    st = (state or "").strip().upper()
    if c and c not in ("US", "USA", "UNITED STATES"):
        return "International"
    if st == "TX":
        return "Texas"
    if st == "CA":
        return "Bay Area" if city_key(city) in BAY_AREA else "Other California"
    if st in STATE_REGION:
        return STATE_REGION[st]
    if st and len(st) > 2:
        return "International"
    return "Unknown"


def _read_gaz(content: bytes) -> pd.DataFrame:
    z = zipfile.ZipFile(io.BytesIO(content))
    df = pd.read_csv(z.open(z.namelist()[0]), sep="\t", dtype=str)
    df.columns = [c.strip() for c in df.columns]
    return df


def build(fetcher: Fetcher | None = None) -> None:
    """Download Census reference files and write the committed Texas geo extracts."""
    f = fetcher or Fetcher(min_interval=1.0)
    retrieved = {}

    def get(key):
        r = f.get(URLS[key], max_age_days=365)
        retrieved[key] = r.retrieved_at
        return r.content

    cbsa = pd.read_excel(io.BytesIO(get("cbsa")), header=2, dtype=str)
    cbsa = cbsa[cbsa["State Name"] == "Texas"].copy()
    cbsa["county_fips"] = cbsa["FIPS State Code"] + cbsa["FIPS County Code"]
    county_cbsa = dict(zip(cbsa["county_fips"], cbsa["CBSA Code"]))
    cbsa_title = dict(zip(cbsa["CBSA Code"], cbsa["CBSA Title"]))

    counties = _read_gaz(get("county"))
    counties = counties[counties["USPS"] == "TX"]
    county_name = dict(zip(counties["GEOID"], counties["NAME"]))

    rel = pd.read_csv(io.BytesIO(get("zcta_county")), sep="|", dtype=str, encoding="utf-8-sig")
    rel = rel[rel["GEOID_COUNTY_20"].str.startswith("48", na=False) & rel["GEOID_ZCTA5_20"].notna()].copy()
    rel["part"] = rel["AREALAND_PART"].astype(float)
    rel = rel.sort_values("part", ascending=False).drop_duplicates("GEOID_ZCTA5_20")
    zip_county = dict(zip(rel["GEOID_ZCTA5_20"], rel["GEOID_COUNTY_20"]))

    z = _read_gaz(get("zcta"))
    z = z[z["GEOID"].isin(zip_county)].copy()
    z["zip"] = z["GEOID"]
    z["lat"] = z["INTPTLAT"].astype(float)
    z["lon"] = z["INTPTLONG"].astype(float)
    z["county_fips"] = z["zip"].map(zip_county)
    z["county"] = z["county_fips"].map(county_name)
    z["cbsa"] = z["county_fips"].map(county_cbsa)
    z["metro"] = z["cbsa"].map(CBSA_TO_METRO).fillna("rest-of-texas")
    zips = z[["zip", "lat", "lon", "county_fips", "county", "cbsa", "metro"]].reset_index(drop=True)

    p = _read_gaz(get("place"))
    p = p[p["USPS"] == "TX"].copy()
    p["lat"] = p["INTPTLAT"].astype(float)
    p["lon"] = p["INTPTLONG"].astype(float)
    p["city"] = p["NAME"].str.replace(r"\s+(city|town|village|CDP)$", "", regex=True)
    p["city_key"] = p["city"].map(city_key)
    p["land"] = p["ALAND"].astype(float)
    p = p.sort_values("land", ascending=False).drop_duplicates("city_key")
    # nearest ZCTA centroid gives the place its county / metro
    zl = zips[["lat", "lon", "county_fips", "county", "cbsa", "metro"]].to_numpy()

    def nearest(lat, lon):
        best, bd = None, 1e9
        for row in zl:
            d = (row[0] - lat) ** 2 + ((row[1] - lon) * math.cos(math.radians(lat))) ** 2
            if d < bd:
                bd, best = d, row
        return best

    near = [nearest(a, b) for a, b in zip(p["lat"], p["lon"])]
    p["county_fips"] = [n[2] for n in near]
    p["county"] = [n[3] for n in near]
    p["cbsa"] = [n[4] for n in near]
    p["metro"] = [n[5] for n in near]
    places = p[["city", "city_key", "lat", "lon", "county_fips", "county", "cbsa", "metro"]].reset_index(drop=True)

    popdf = pd.read_csv(io.BytesIO(get("pop")), dtype=str, encoding="latin-1")
    popdf = popdf[(popdf["STATE"] == "48") & (popdf["COUNTY"] != "000")]
    pop = {s_ + c: int(v) for s_, c, v in zip(popdf["STATE"], popdf["COUNTY"], popdf["POPESTIMATE2024"])}
    metros = {}
    for key, (name, short, codes) in METROS.items():
        if codes:
            fips = [c for c, cb in county_cbsa.items() if cb in codes]
        else:
            fips = [c for c in county_name if county_cbsa.get(c) not in CBSA_TO_METRO]
        sub = zips[zips["county_fips"].isin(fips)]
        metros[key] = {
            "name": name, "short": short, "cbsa": list(codes),
            "cbsa_titles": [cbsa_title[c] for c in codes],
            "counties": sorted(county_name[c] for c in fips if c in county_name),
            "population": sum(pop.get(c, 0) for c in fips),
            "lat": round(float(sub["lat"].mean()), 4) if len(sub) else None,
            "lon": round(float(sub["lon"].mean()), 4) if len(sub) else None,
        }
    # label positions: principal city centroid reads better than a mean of ZIP centroids
    principal = {"austin": "austin", "dfw": "dallas", "houston": "houston", "san-antonio": "san antonio",
                 "el-paso": "el paso", "rgv": "mcallen", "college-station": "college station",
                 "lubbock": "lubbock", "waco": "waco", "permian": "midland",
                 "corpus-christi": "corpus christi", "killeen-temple": "killeen",
                 "east-texas": "tyler", "amarillo": "amarillo", "beaumont": "beaumont",
                 "laredo": "laredo", "abilene": "abilene"}
    pk = places.set_index("city_key")
    for key, ck in principal.items():
        metros[key]["lat"] = round(float(pk.loc[ck, "lat"]), 4)
        metros[key]["lon"] = round(float(pk.loc[ck, "lon"]), 4)
    metros["rest-of-texas"]["lat"], metros["rest-of-texas"]["lon"] = 31.3, -100.1

    # national city centroids: used only to place out-of-state investors for flow arcs
    us = _read_gaz(get("place"))
    us["city_key"] = us["NAME"].str.replace(r"\s+(city|town|village|CDP|borough|municipality)$", "", regex=True).map(city_key)
    us["lat"] = us["INTPTLAT"].astype(float).round(3)
    us["lon"] = us["INTPTLONG"].astype(float).round(3)
    us["land"] = us["ALAND"].astype(float)
    us = us.sort_values("land", ascending=False).drop_duplicates(["USPS", "city_key"])
    us = us.rename(columns={"USPS": "state"})[["state", "city_key", "lat", "lon"]]

    config.EXTRACTS.mkdir(parents=True, exist_ok=True)
    us.to_parquet(US_PLACE_FILE, index=False)
    zips.to_parquet(ZIP_FILE, index=False)
    places.to_parquet(PLACE_FILE, index=False)
    METRO_FILE.write_text(json.dumps({
        "source": "U.S. Census Bureau: 2024 Gazetteer, 2020 ZCTA-county relationship, July 2023 CBSA "
                  "delineation, Vintage 2024 county population estimates",
        "source_urls": URLS, "retrieved_at": retrieved, "population_vintage": "Vintage 2024 estimates (July 1, 2024)",
        "metros": metros}, indent=1))


_city_fix = {
    "ft worth": "fort worth", "ft. worth": "fort worth", "the woodlands": "the woodlands",
    "woodlands": "the woodlands", "dfw airport": "dallas", "n richland hills": "north richland hills",
    "mc kinney": "mckinney", "mc allen": "mcallen", "west lake hills": "west lake hills",
    "westlake hills": "west lake hills", "bryan/college station": "college station",
    "spring": "spring", "saint hedwig": "st. hedwig", "ft. bliss": "fort bliss",
}


def city_key(city: str | None) -> str | None:
    if not city:
        return None
    s = re.sub(r"\s+", " ", str(city).strip().lower())
    s = re.sub(r",?\s*(tx|texas)\.?$", "", s).strip(" ,.")
    s = _city_fix.get(s, s)
    s = re.sub(r"^ft\.? ", "fort ", s)
    s = re.sub(r"^st ", "st. ", s)
    return s or None


@lru_cache(maxsize=1)
def _tables():
    zips = pd.read_parquet(ZIP_FILE).set_index("zip").to_dict("index")
    places = pd.read_parquet(PLACE_FILE).set_index("city_key").to_dict("index")
    return zips, places


@lru_cache(maxsize=1)
def _us_places() -> dict:
    df = pd.read_parquet(US_PLACE_FILE)
    return {(a, b): (c, d) for a, b, c, d in zip(df["state"], df["city_key"], df["lat"], df["lon"])}


def locate_us(city: str | None, state: str | None) -> tuple[float, float] | None:
    """City centroid anywhere in the U.S. (for investor HQs)."""
    if not city or not state:
        return None
    return _us_places().get((state.strip().upper(), city_key(city)))


@lru_cache(maxsize=1)
def metros() -> dict:
    return json.loads(METRO_FILE.read_text())["metros"]


def locate(zip_code: str | None, city: str | None) -> dict | None:
    """Resolve (zip, city) to a ZIP- or city-level point inside Texas, or None."""
    zips, places = _tables()
    ck = city_key(city)
    if zip_code and zip_code in zips:
        r = zips[zip_code]
        disp = places[ck]["city"] if ck in places else (str(city).strip().title() if city else None)
        return {"lat": r["lat"], "lon": r["lon"], "zip": zip_code, "city": disp, "county": r["county"],
                "metro": r["metro"], "precision": "zip"}
    if ck and ck in places:
        r = places[ck]
        return {"lat": r["lat"], "lon": r["lon"], "zip": None, "city": r["city"], "county": r["county"],
                "metro": r["metro"], "precision": "city"}
    return None


if __name__ == "__main__":
    build()
    print(json.dumps({k: (v["population"], len(v["counties"])) for k, v in metros().items()}, indent=1))
