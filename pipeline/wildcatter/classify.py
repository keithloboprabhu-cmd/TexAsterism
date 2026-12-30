"""Industry classifier: transparent keyword and source-code rules, multi-label.

Inputs per company: free text (descriptions, award titles and abstracts), sector hints exactly
as investors or programs word them, federal agencies that funded it, and the Form D industry
group. Output: up to three tags ordered by score; 'other' when nothing reaches the threshold.

The rules are deliberately simple so a reader can see why a company got a tag
(`explain=True` returns the matched terms). Accuracy on a labelled sample is reported in
METHODOLOGY.md and tested in tests/test_classify.py.
"""
from __future__ import annotations

import re
from collections import Counter

TAXONOMY = [
    ("ai-software", "AI & software"),
    ("semiconductors", "Semiconductors"),
    ("defense", "Defense"),
    ("space", "Space"),
    ("energy-climate", "Energy & climate"),
    ("health-bio", "Health & bio"),
    ("fintech", "Fintech"),
    ("edtech", "Edtech"),
    ("robotics-manufacturing", "Robotics & manufacturing"),
    ("mobility", "Mobility"),
    ("consumer-cpg", "Consumer goods"),
    ("proptech", "Proptech"),
    ("agtech", "Agtech"),
    ("cybersecurity", "Cybersecurity"),
    ("other", "Not classified"),
]
TAGS = [t for t, _ in TAXONOMY]
THRESHOLD = 2.0
MAX_TAGS = 3

# (pattern, weight). Patterns are matched on lower-cased text with word boundaries added.
K: dict[str, list[tuple[str, float]]] = {
    "ai-software": [
        (r"artificial intelligence|machine learning|deep learning|generative ai|large language model|llms?|computer vision|natural language processing|neural network", 3),
        (r"ai", 2.5), (r"saas|software[- ]as[- ]a[- ]service", 3), (r"software", 2), (r"cloud|api|apis|developer tools?|devops|open[- ]source", 1.5),
        (r"platform|analytics|data|app|apps|mobile app|automation|workflow|enterprise|b2b|crm|marketplace|digital", 1),
        (r"business technology|information technology|enterprise software|martech|adtech|hr ?tech|legal ?tech", 2.5),
    ],
    "semiconductors": [
        (r"semiconductors?|integrated circuits?|asics?|fpgas?|wafers?|lithography|chip design|chipmaker|microchips?|system[- ]on[- ]chip|soc|silicon carbide|gallium nitride|gan|sic|transistors?|mosfets?|cmos|photonic integrated|silicon photonics|eda|foundry|foundries|dram|nand|fab|fabs|advanced packaging|chiplets?", 3),
        (r"chips?|photonics?|mems|microelectronics?|nanofabrication|thin[- ]film|epitax\w*|optoelectronic\w*", 2),
    ],
    "defense": [
        (r"defen[sc]e|military|warfighters?|dod|missiles?|munitions?|weapons?|battlefield|counter[- ]?uas|national security|hypersonics?|electronic warfare|isr|darpa|socom|combat|tactical|armed forces|intelligence community", 3),
        (r"army|navy|air force|marine corps|space force|naval|dual[- ]use|radar|govtech|government", 1.5),
    ],
    "space": [
        (r"satellites?|spacecraft|launch vehicles?|rockets?|orbital|in[- ]orbit|low earth orbit|leo|lunar|cubesats?|smallsats?|astronauts?|space station|in[- ]space|spaceflight|deep space|planetary|microgravity|aerospace", 3),
        (r"space|nasa|orbit|propulsion|moon|mars", 2),
    ],
    "energy-climate": [
        (r"oil and gas|oil & gas|oilfield|upstream|midstream|downhole|wellbore|drilling|hydraulic fracturing|petroleum|lng|refinery|refining|petrochemical", 3),
        (r"solar|photovoltaic|wind turbines?|battery|batteries|energy storage|grid|microgrid|hydrogen|electrolyz\w+|geothermal|nuclear|fusion|fission|carbon capture|ccus|decarboni[sz]\w+|emissions?|methane|renewables?|clean ?tech|climate ?tech|climate|biofuels?|net[- ]zero|sustainab\w+|carbon|energy transition|electrification|fuel cells?|recycling|circular economy|water treatment|desalination", 2.5),
        (r"energy|power|utility|utilities|fuel|electricity|reservoir|water", 1.5),
    ],
    "health-bio": [
        (r"therapeutics?|biotech\w*|pharma\w*|oncology|cancer|clinical|patients?|diagnostics?|medical devices?|med ?tech|vaccines?|antibod\w+|gene therapy|cell therapy|genomics?|telehealth|telemedicine|digital health|health ?care|health ?tech|hospitals?|surgical|surgery|biopharma|life sciences?|drug discovery|drug delivery|immuno\w+|neuro\w+|cardio\w+|tumou?rs?|disease|biomedical|biolog\w+|medicine|physicians?|nursing|dental|mental health|wellness clinic|bioscience|precision medicine|crispr|fda", 3),
        (r"health|medical|drugs?|care|biomarkers?|protein|molecular|tissue|implants?|wound|infection|diabetes|alzheimer\w*|rna|dna", 1.5),
    ],
    "fintech": [
        (r"fin ?tech|payments?|banking|neobank|lending|loans?|insur ?tech|insurance|credit|wealth management|trading|crypto\w*|blockchain|defi|bitcoin|payroll|accounting|invoic\w+|underwriting|fraud|treasury|remittances?|financial services|financial technology|capital markets|mortgage", 3),
        (r"financial|finance|bank|banks|tax|billing|expenses?|investing|investors?", 1.2),
    ],
    "edtech": [
        (r"ed ?tech|education technology|students?|teachers?|classrooms?|k-?12|tutoring|curriculum|e-?learning|learning platform|higher education|schools?|workforce training|upskilling|stem education|online courses?", 3),
        (r"education|learning|training|college|university", 1.2),
    ],
    "robotics-manufacturing": [
        (r"robots?|robotics?|additive manufacturing|3d[- ]print\w*|industrial automation|factory|factories|machining|cnc|welding|advanced manufacturing|manufacturing|composites?|advanced materials|nanomaterials?|coatings?|industrial iot|industry 4\.0|machine tools?|cobots?|metrology|hardware", 3),
        (r"industrial|materials?|sensors?|automation|fabrication|production|supply chain|warehouse|inspection|construction equipment", 1.2),
    ],
    "mobility": [
        (r"autonomous vehicles?|self[- ]driving|electric vehicles?|evs?|ev charging|automotive|trucking|freight|logistics|fleets?|aviation|aircraft|evtol|drones?|uavs?|uas|unmanned|transportation|ride ?shar\w+|micromobility|last[- ]mile|maritime|vessels?|shipping|rail|airlines?|mobility|delivery", 3),
        (r"vehicles?|transport|cars?|trucks?|flight|airport|parking|travel", 1.2),
    ],
    "consumer-cpg": [
        (r"cpg|consumer packaged goods|consumer products?|food|beverages?|snacks?|drinks?|apparel|fashion|beauty|skincare|cosmetics?|e-?commerce|d2c|dtc|direct[- ]to[- ]consumer|restaurants?|pets?|fitness|gaming|games?|esports|entertainment|streaming|social network|dating|consumer|retail|grocery|coffee|spirits|beer|wine|tequila|wellness|supplements?|baby|kids|toys?|hospitality|creator economy|music|sports", 3),
        (r"brand|brands|lifestyle|shopping|media|community|family|home goods|outdoor", 1.2),
    ],
    "proptech": [
        (r"prop ?tech|real estate|con ?tech|construction tech\w*|home ?buy\w+|rentals?|landlords?|tenants?|property management|smart home|home services|multifamily|commercial real estate|homeowners?|housing|construction|building materials|hvac|contractors?|architecture|co-?working", 3),
        (r"property|properties|home|homes|buildings?|built environment|facilities", 1.2),
    ],
    "agtech": [
        (r"ag ?tech|agricultur\w+|farms?|farming|farmers?|crops?|livestock|cattle|ranch\w*|irrigation|soil|aquaculture|precision ag\w*|fertili[sz]ers?|pesticides?|food safety|agri-?food|poultry|dairy|harvest\w*|greenhouse|vertical farm\w*|animal health|veterinar\w+", 3),
        (r"plants?|seeds?|rural|food supply", 1.2),
    ],
    "cybersecurity": [
        (r"cyber ?security|cyber|infosec|information security|network security|data security|cloud security|encryption|cryptograph\w+|zero[- ]trust|identity management|identity and access|threat detection|threat intelligence|malware|ransomware|phishing|vulnerabilit\w+|penetration testing|authentication|endpoint|intrusion|siem|soc 2|devsecops|data privacy|post-quantum", 3),
        (r"security|privacy|secure|compliance|fraud detection", 1.2),
    ],
}
_COMPILED = {tag: [(re.compile(r"(?<![a-z0-9])(?:" + p + r")(?![a-z0-9])"), w) for p, w in pats] for tag, pats in K.items()}

AGENCY_HINT = {  # federal funder -> (tag, weight per award, cap)
    "Department of Defense": ("defense", 1.0, 3.0),
    "National Aeronautics and Space Administration": ("space", 1.5, 3.0),
    "Department of Health and Human Services": ("health-bio", 2.0, 4.0),
    "Department of Energy": ("energy-climate", 1.5, 3.0),
    "Department of Agriculture": ("agtech", 2.0, 3.0),
    "Department of Transportation": ("mobility", 1.5, 3.0),
    "Department of Education": ("edtech", 2.5, 3.0),
}
# "Other Technology" is left out: it is the box a chip maker, a battery maker and an app all tick, and says nothing of which.
FORMD_HINT = {  # SEC Form D "industry group" -> tag weight
    "Biotechnology": ("health-bio", 3), "Pharmaceuticals": ("health-bio", 3), "Health Insurance": ("health-bio", 2),
    "Hospitals and Physicians": ("health-bio", 2), "Other Health Care": ("health-bio", 2.5),
    "Computers": ("ai-software", 2), "Telecommunications": ("ai-software", 1.5),
    "Coal Mining": ("energy-climate", 2), "Electric Utilities": ("energy-climate", 2.5), "Energy Conservation": ("energy-climate", 3),
    "Environmental Services": ("energy-climate", 2), "Oil and Gas": ("energy-climate", 2.5), "Other Energy": ("energy-climate", 2.5),
    "Commercial Banking": ("fintech", 1.5), "Insurance": ("fintech", 1.5), "Investing": ("fintech", 1), "Other Banking and Financial Services": ("fintech", 2),
    "Agriculture": ("agtech", 3), "Manufacturing": ("robotics-manufacturing", 2.5), "Retailing": ("consumer-cpg", 2),
    "Restaurants": ("consumer-cpg", 2), "Airlines and Airports": ("mobility", 2.5), "Other Travel": ("consumer-cpg", 1.5),
    "Lodging and Conventions": ("consumer-cpg", 1.5), "Tourism and Travel Services": ("consumer-cpg", 1.5),
    "Construction": ("proptech", 1.5), "Commercial": ("proptech", 1.5), "Residential": ("proptech", 1.5), "Other Real Estate": ("proptech", 1.5),
}


def classify(text: str = "", sector_hints: list[str] | None = None, agencies: Counter | dict | None = None,
             formd_groups: list[str] | None = None, explain: bool = False, name: str = ""):
    """Return ordered tag list (or (tags, reasons) with explain=True)."""
    scores: Counter = Counter()
    why: dict[str, list[str]] = {t: [] for t in TAGS}
    t = " " + re.sub(r"\s+", " ", (text or "").lower()) + " "
    for tag, pats in _COMPILED.items():
        for rx, w in pats:
            hits = set(rx.findall(t))
            if hits:
                # repeated mentions count, with diminishing returns
                scores[tag] += w * min(1 + 0.25 * (len(hits) - 1), 1.75)
                why[tag].extend(sorted(hits)[:4])
    # a company's own name is often the only clue ("X Therapeutics", "Y Robotics"): treat it like a stated sector
    nm = " ".join(w for w in re.split(r"[^a-z0-9]+", (name or "").lower()) if w)
    nm += "".join(f" {x}" for sfx, x in (("bio", "biotech"), ("pharma", "pharma"), ("health", "health"), ("robotics", "robotics"), ("foods", "food"), ("medical", "medical"),
                                         ("rx", "medicine"), ("pay", "payments"), ("power", "power"), ("med", "medical"), ("genics", "biotech"), ("bot", "robotics"))
                  if any(w != sfx and w.endswith(sfx) and len(w) > len(sfx) + 1 for w in nm.split()) or sfx in ("foods",) and sfx in nm.split())
    hints = [(h, f"sector: {h.strip()[:40]}") for h in sector_hints or [] if h] + ([(nm, "company name")] if nm else [])
    for hint, shown in hints:
        h = " " + hint.lower() + " "
        for tag, pats in _COMPILED.items():
            for rx, w in pats:
                if rx.search(h):
                    scores[tag] += w * 1.5
                    why[tag].append(shown)
                    break
    for ag, n in (agencies or {}).items():
        if ag in AGENCY_HINT:
            tag, w, cap = AGENCY_HINT[ag]
            if tag == "defense" and not why[tag]:
                cap = 1.5       # the Pentagon funds sleep apps and coaching too: its money alone does not make a defense company
            scores[tag] += min(w * n, cap)
            why[tag].append(f"{n} award(s) from {ag}")
    for g in formd_groups or []:
        if g in FORMD_HINT:
            tag, w = FORMD_HINT[g]
            scores[tag] += w
            why[tag].append(f"Form D industry group: {g}")
    ranked = [(tag, s) for tag, s in scores.most_common() if s >= THRESHOLD]
    # generic 'ai-software' words appear in most descriptions: keep it primary only if it clearly leads
    if len(ranked) >= 2 and ranked[0][0] == "ai-software" and ranked[1][1] >= 0.8 * ranked[0][1]:
        ranked[0], ranked[1] = ranked[1], ranked[0]
    top = ranked[0][1] if ranked else 0
    tags = [tag for tag, s in ranked if s >= 0.45 * top][:MAX_TAGS] or ["other"]
    if explain:
        return tags, {tag: {"score": round(scores[tag], 2), "matched": list(dict.fromkeys(why[tag]))[:6]} for tag in tags if tag != "other"}
    return tags


def load_read(path=None) -> dict[str, list[str]]:
    """{company id, and normalized name when one company has it: tags} of industries_read.csv: what a reader chose from the text on file.
    These stand in place of what the keywords give."""
    import csv

    from . import config
    from .names import normalize_name
    path = path or config.CURATED / "industries_read.csv"
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    names = [normalize_name(r["name"]) for r in rows]
    out = {n: r["tags"].split("|") for n, r in zip(names, rows) if names.count(n) == 1}
    return out | {r["company_id"]: r["tags"].split("|") for r in rows}
