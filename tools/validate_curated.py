#!/usr/bin/env python3
"""Schema and rule checks for everything under data/curated. Exit 1 on any violation."""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUR = ROOT / "data" / "curated"
sys.path.insert(0, str(ROOT / "pipeline"))
from wildcatter.config import DENY_HOSTS  # noqa: E402

SCHEMAS = {
    "investors.csv": "slug,name,type,hq_city,hq_state,hq_country,website,portfolio_url,stages,sectors,founded_year,description,source_url,retrieved_at,notes",
    "programs.csv": "slug,name,type,operator,hq_city,hq_state,website,source_url,retrieved_at,notes",
    "portfolio": "company_name,company_url,hq_city,hq_state,status,description,sector,first_investment_year,source_url,retrieved_at,extraction",
    "programs": "company_name,company_url,hq_city,hq_state,cohort,year,description,sector,source_url,retrieved_at,extraction",
    "rounds": "company_name,company_url,hq_city,hq_state,announced_date,amount_usd,amount_kind,stage,investors,lead_investors,source_url,source_name,source_date,retrieved_at,extraction,notes",
    "exits": "company_name,company_url,hq_city,hq_state,exit_type,exit_date,acquirer,price_usd,source_url,source_name,retrieved_at,extraction,notes",
    "state": "recipient_name,recipient_url,hq_city,hq_state,program,award_date,amount_usd,purpose,source_url,source_name,retrieved_at,extraction,notes",
}
ENUMS = {
    ("investors.csv", "type"): {"vc", "cvc", "angel_group", "family_office", "accelerator", "university_fund", "state_fund", "growth_pe", "unknown"},
    ("programs.csv", "type"): {"accelerator", "incubator", "competition", "student_competition", "university_spinout_list", "state_program", "membership"},
    ("portfolio", "status"): {"active", "exited", "unknown", ""},
    ("rounds", "amount_kind"): {"equity", "debt", "grant", "contract", "withdrawn", "mixed", "undisclosed"},   # 'contract' (a customer contract reported as funding) and 'withdrawn' (no round behind the row) are never loaded
    ("rounds", "extraction"): {"ai_extracted", "manual"},
    ("exits", "exit_type"): {"acquired", "ipo", "spac", "direct_listing", "shutdown", "moved_out"},
}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")
STREET = re.compile(r"\b\d{2,6}\s+\w+(\s\w+)?\s+(st|street|ave|avenue|blvd|boulevard|rd|road|dr|drive|ln|lane|pkwy|hwy|suite|ste)\b\.?", re.I)

# Lists that test coverage. Their members must never be collected, from any source: (program file stem, year) and phrases.
HELD_OUT = {("masschallenge-texas", "2019")}
HELD_OUT_TEXT = re.compile(r"technology fast 500|fast500|masschallenge-texas-selects-74|a-list-awards|best-tech-startups-in-houston", re.I)

errors = []

# One sentence on what a company does, written from a page a reader opened.
PUFF = re.compile(r"\b(leading|innovative|cutting[- ]edge|world[- ]class|revolutioni\w+|best[- ]in[- ]class|state[- ]of[- ]the[- ]art|next[- ]generation|AI[- ]powered|game[- ]chang\w+|seamless\w*|empower\w*)\b", re.I)
if (CUR / "descriptions.csv").exists():
    with (CUR / "descriptions.csv").open(newline="", encoding="utf-8") as fh:
        for n, r in enumerate(csv.DictReader(fh), 2):
            d = r["description"]
            if not r["company_id"] or not (d or r["website"]):
                errors.append(f"descriptions.csv:{n}: needs a company and a sentence or a website")
            if d and (len(d) > 160 or PUFF.search(d) or not r["desc_url"].startswith("https://") and not r["desc_url"].startswith("http://")):
                errors.append(f"descriptions.csv:{n}: {r['company_id']}: too long, puffed up, or without a page: {d}")
            if EMAIL.search(d) or PHONE.search(d) or "/" in r["website"]:
                errors.append(f"descriptions.csv:{n}: {r['company_id']}: contact details, or a website that is not a bare domain")

# Industries chosen by a reader from the text on file.
TAGS = set("ai-software semiconductors defense space energy-climate health-bio fintech edtech robotics-manufacturing mobility consumer-cpg proptech agtech cybersecurity other".split())
if (CUR / "industries_read.csv").exists():
    with (CUR / "industries_read.csv").open(newline="", encoding="utf-8") as fh:
        seen = set()
        for n, r in enumerate(csv.DictReader(fh), 2):
            t = r["tags"].split("|")
            if r["company_id"] in seen or not set(t) <= TAGS or len(t) > 3 or len(set(t)) != len(t) or "other" in t and len(t) > 1 or not r["basis"]:
                errors.append(f"industries_read.csv:{n}: {r['company_id']}: twice, or a tag that is not on the list: {r['tags']}")
            seen.add(r["company_id"])


def check(path: Path, kind: str):
    want = SCHEMAS[kind].split(",")
    with path.open(newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != want:
            errors.append(f"{path.relative_to(ROOT)}: header mismatch\n   got  {rd.fieldnames}\n   want {want}")
            return
        for i, row in enumerate(rd, start=2):
            where = f"{path.relative_to(ROOT)}:{i}"
            name_col = want[0] if kind not in ("investors.csv", "programs.csv") else "name"
            if not (row.get(name_col) or "").strip():
                errors.append(f"{where}: empty {name_col}")
            src = row.get("source_url", "")
            closed = kind == "rounds" and row.get("amount_kind") == "withdrawn" and not src   # its only page is closed to our reader: no fact, no link
            if closed and any(row.get(k) for k in ("announced_date", "amount_usd", "stage", "investors", "lead_investors", "hq_city", "hq_state")):
                errors.append(f"{where}: a withdrawn row with no source_url may hold no facts")
            if not closed and not src.startswith("http"):
                errors.append(f"{where}: missing source_url")
            if any(d in src for d in DENY_HOSTS):
                errors.append(f"{where}: deny-listed source {src}")
            if not DATE.match(row.get("retrieved_at", "")):
                errors.append(f"{where}: retrieved_at must be YYYY-MM-DD")
            for col in ("announced_date", "source_date", "exit_date", "award_date"):
                v = row.get(col)
                if v and not DATE.match(v):
                    errors.append(f"{where}: {col}={v!r} not ISO")
            for col in ("amount_usd", "price_usd", "founded_year", "first_investment_year", "year"):
                v = row.get(col)
                if v and not re.match(r"^\d+$", v):
                    errors.append(f"{where}: {col}={v!r} not a whole number")
            for (k, col), allowed in ENUMS.items():
                if k == kind and row.get(col, "") not in allowed:
                    errors.append(f"{where}: {col}={row.get(col)!r} not in {sorted(allowed)}")
            if kind == "programs" and (path.stem, row.get("year", "")) in HELD_OUT or HELD_OUT_TEXT.search(" ".join(v or "" for v in row.values())):
                errors.append(f"{where}: comes from a held-out coverage list")
            note = row.get("notes") or ""
            if kind == "rounds" and "secondary_usd" in note and not re.search(r"\bsecondary_usd=(\d+|unknown)\b", note):
                errors.append(f"{where}: notes should say secondary_usd=<whole dollars> or secondary_usd=unknown")
            st = row.get("hq_state", "")
            if st and not re.match(r"^[A-Z]{2}$", st) and kind != "investors.csv":
                errors.append(f"{where}: hq_state={st!r} should be a 2-letter code")
            blob = " ".join(v or "" for k, v in row.items() if k not in ("source_url", "company_url", "website", "portfolio_url", "recipient_url"))
            if EMAIL.search(blob) or "mailto:" in " ".join(v or "" for v in row.values()):
                errors.append(f"{where}: contains an email address")
            if PHONE.search(blob):
                errors.append(f"{where}: contains a phone number")
            if STREET.search(" ".join((row.get("hq_city") or "", row.get("notes") or ""))):
                errors.append(f"{where}: looks like a street address")
            if len(row.get("description") or "") > 300:
                errors.append(f"{where}: description longer than 300 chars")


for d, name in (("investors", "investors.csv"), ("program_index", "programs.csv")):
    for p in sorted((CUR / d).glob("*.csv")):
        check(p, name)
for kind in ("portfolio", "programs", "rounds", "exits", "state"):
    for p in sorted((CUR / kind).glob("*.csv")):
        check(p, kind)
def check_not_same(path: Path):
    """company_not_same.csv: two records a rule would join that a person found to be different companies."""
    if not path.exists():
        return
    with path.open(newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != ["a", "b", "reason"]:
            errors.append(f"{path.name}: header should be a,b,reason")
            return
        for n, row in enumerate(rd, start=2):
            if not (row["a"] and row["b"] and row["a"] != row["b"] and len(row["reason"]) >= 20):
                errors.append(f"{path.name}:{n}: needs two different record ids and a reason")


def check_same(p: Path, apart: Path):
    """company_same.csv: two records no rule can join that a person found to be one company."""
    no = {frozenset((r["a"], r["b"])) for r in csv.DictReader(apart.open(encoding="utf-8"))}
    for i, r in enumerate(csv.DictReader(p.open(encoding="utf-8")), 2):
        if not (r["a"] and r["b"] and r["name"] and r["reason"]) or r["a"] == r["b"]:
            err(p, i, "needs two different record ids, a name and a reason")
        if frozenset((r["a"], r["b"])) in no:
            err(p, i, "the same pair is also listed as different companies")


check_not_same(CUR / "company_not_same.csv")
check_same(CUR / "company_same.csv", CUR / "company_not_same.csv")


def check_investor_hq(path: Path):
    """investors/hq.csv: one place per investor, never without one, and always with the words or the filing it rests on."""
    if not path.exists():
        return
    seen = set()
    with path.open(newline="", encoding="utf-8") as fh:
        for i, row in enumerate(csv.DictReader(fh), start=2):
            where, st, co = f"{path.relative_to(ROOT)}:{i}", row["hq_state"], row["hq_country"]
            if row["slug"] in seen or row["name"].lower() in seen:
                errors.append(f"{where}: investor listed twice")
            seen |= {row["slug"], row["name"].lower()}
            if not co or not (row["hq_city"] or st):
                errors.append(f"{where}: needs a country and a city or state; leave an unplaced investor out")
            if (co == "US") != bool(re.match(r"^[A-Z]{2}$", st)):
                errors.append(f"{where}: a U.S. place needs its two-letter state, and only a U.S. place has one")
            how = re.match(r"^(own site|parent|press|Form ADV|Form D): .{15,}", row["notes"])
            if not how:
                errors.append(f"{where}: notes must start 'own site: ', 'parent: ', 'press: ', 'Form ADV: ' or 'Form D: ' and say what the source shows")
            elif (not how.group(1).startswith("Form")) == ("sec.gov" in row["source_url"]):
                errors.append(f"{where}: notes name another kind of source than source_url")


check_investor_hq(CUR / "investors" / "hq.csv")


def check_decisions(path: Path):
    """round_decisions.csv: which records are (or are not) the same money, each with a reason a reader can check."""
    want = "company,a,b,verdict,reason,source_url,decided_on".split(",")
    if not path.exists():
        return
    with path.open(newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != want:
            errors.append(f"{path.relative_to(ROOT)}: header mismatch\n   got  {rd.fieldnames}\n   want {want}")
            return
        for i, row in enumerate(rd, start=2):
            where = f"{path.relative_to(ROOT)}:{i}"
            if not row["company"].strip():
                errors.append(f"{where}: empty company")
            if row["verdict"] not in ("same", "part_of", "different"):
                errors.append(f"{where}: verdict={row['verdict']!r} not in ['different', 'part_of', 'same']")
            for col in ("a", "b"):
                if not re.match(r"^(formd:\d{10}-\d{2}-\d{6}|news:(\d{4}-\d{2}-\d{2}|nd):\d*)$", row[col]):
                    errors.append(f"{where}: {col}={row[col]!r} is not a Form D accession or news:<date>:<amount>")
            if row["a"] == row["b"]:
                errors.append(f"{where}: a and b are the same record")
            if len(row["reason"]) < 40:
                errors.append(f"{where}: the reason must say what the source shows")
            if not row["source_url"].startswith("http") or any(d in row["source_url"] for d in DENY_HOSTS):
                errors.append(f"{where}: missing or deny-listed source_url")
            if not DATE.match(row["decided_on"]):
                errors.append(f"{where}: decided_on must be YYYY-MM-DD")


check_decisions(CUR / "round_decisions.csv")


def check_listings(path: Path):
    """listings.csv: the day a company's shares were first on a stock exchange, with a page that shows it."""
    want = "company,listed_on,date_basis,delisted_on,exchange,ticker,how,source_url,retrieved_at,notes".split(",")
    with path.open(newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != want:
            errors.append(f"{path.relative_to(ROOT)}: header mismatch\n   got  {rd.fieldnames}\n   want {want}")
            return
        seen = set()
        for i, row in enumerate(rd, start=2):
            where = f"{path.relative_to(ROOT)}:{i}"
            if not row["company"].strip() or row["company"].lower() in seen:
                errors.append(f"{where}: empty or repeated company")
            seen.add(row["company"].lower())
            if not DATE.match(row["listed_on"]) or not DATE.match(row["retrieved_at"]) or (row["delisted_on"] and not DATE.match(row["delisted_on"])):
                errors.append(f"{where}: dates must be YYYY-MM-DD")
            elif row["delisted_on"] and row["delisted_on"] <= row["listed_on"]:
                errors.append(f"{where}: delisted before it was listed")
            if row["date_basis"] not in ("exact", "listed_by"):
                errors.append(f"{where}: date_basis={row['date_basis']!r} not in ['exact', 'listed_by']")
            if not row["exchange"].strip() or re.search(r"otc|over.the.counter|pink", row["exchange"], re.I):
                errors.append(f"{where}: needs a stock exchange; quotation over the counter is not a listing")
            if not row["source_url"].startswith("http") or any(d in row["source_url"] for d in DENY_HOSTS):
                errors.append(f"{where}: missing or deny-listed source_url")


def check_labels(path: Path):
    """round_labels.csv: a record a person read and found not to be venture equity raised by a Texas startup."""
    want = "company,ref,label,reason,source_url,decided_on".split(",")
    with path.open(newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != want:
            errors.append(f"{path.relative_to(ROOT)}: header mismatch\n   got  {rd.fieldnames}\n   want {want}")
            return
        seen = set()
        for i, row in enumerate(rd, start=2):
            where = f"{path.relative_to(ROOT)}:{i}"
            if not row["company"].strip() or (row["company"].lower(), row["ref"]) in seen:
                errors.append(f"{where}: empty company or a record labelled twice")
            seen.add((row["company"].lower(), row["ref"]))
            if not re.match(r"^(formd:\d{10}-\d{2}-\d{6}|news:(\d{4}-\d{2}-\d{2}|nd):\d*)$", row["ref"]):
                errors.append(f"{where}: ref={row['ref']!r} is not a Form D accession or news:<date>:<amount>")
            if row["label"] not in ("no_new_money", "outside_texas", "undisclosed", "debt", "tax_equity"):
                errors.append(f"{where}: label={row['label']!r} is not known")
            if len(row["reason"]) < 40:
                errors.append(f"{where}: the reason must say what the source shows")
            if not row["source_url"].startswith("http") or any(d in row["source_url"] for d in DENY_HOSTS):
                errors.append(f"{where}: missing or deny-listed source_url")
            if not DATE.match(row["decided_on"]):
                errors.append(f"{where}: decided_on must be YYYY-MM-DD")


def check_support(path: Path):
    """amount_support.csv: a page that confirms a Form D amount far above the company's other offerings."""
    want = "company,ref,amount_usd,source_url,checked_on,note".split(",")
    with path.open(newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != want:
            errors.append(f"{path.relative_to(ROOT)}: header mismatch\n   got  {rd.fieldnames}\n   want {want}")
            return
        for i, row in enumerate(rd, start=2):
            where = f"{path.relative_to(ROOT)}:{i}"
            if not row["company"].strip() or not re.match(r"^formd:\d{10}-\d{2}-\d{6}$", row["ref"]):
                errors.append(f"{where}: needs a company and the accession of its filing")
            if not re.match(r"^\d+$", row["amount_usd"]):
                errors.append(f"{where}: amount_usd must be the figure on the page, in dollars")
            own = "sec.gov" in row["source_url"]       # the filing may speak for itself only in its own quoted words, never by repeating its amount
            if own and row["ref"].removeprefix("formd:").replace("-", "") in row["source_url"] and re.search(r'"[^"]{20,}"', row["note"]):
                own = False
            if not row["source_url"].startswith("http") or own or any(d in row["source_url"] for d in DENY_HOSTS):
                errors.append(f"{where}: the page must be another source than the filing (or the filing's own words, quoted), and not a deny-listed one")
            if not DATE.match(row["checked_on"]) or len(row["note"]) < 40:
                errors.append(f"{where}: needs checked_on (YYYY-MM-DD) and a note of what the page says")


check_support(CUR / "amount_support.csv")
check_listings(CUR / "listings.csv")
check_labels(CUR / "round_labels.csv")
if errors:
    print("\n".join(errors[:200]))
    print(f"\n{len(errors)} problem(s)")
    sys.exit(1)
print("curated data OK")
