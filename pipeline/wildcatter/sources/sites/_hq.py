"""Shared helper for parsers whose pages state a headquarters as free text. Returns
(city, state) only when the text is exactly one US "City, State"; otherwise two empty strings."""
import re

_NAMES = ("Alabama AL Alaska AK Arizona AZ Arkansas AR California CA Colorado CO Connecticut CT Delaware DE "
          "Florida FL Georgia GA Hawaii HI Idaho ID Illinois IL Indiana IN Iowa IA Kansas KS Kentucky KY "
          "Louisiana LA Maine ME Maryland MD Massachusetts MA Michigan MI Minnesota MN Mississippi MS "
          "Missouri MO Montana MT Nebraska NE Nevada NV Ohio OH Oklahoma OK Oregon OR Pennsylvania PA "
          "Tennessee TN Texas TX Utah UT Vermont VT Virginia VA Washington WA Wisconsin WI Wyoming WY").split()
STATES = dict(zip(_NAMES[::2], _NAMES[1::2]))
STATES.update({"New York": "NY", "New Jersey": "NJ", "New Mexico": "NM", "New Hampshire": "NH",
               "North Carolina": "NC", "North Dakota": "ND", "South Carolina": "SC", "South Dakota": "SD",
               "Rhode Island": "RI", "West Virginia": "WV"})
_CODES = set(STATES.values())


def city_state(text: str) -> tuple[str, str]:
    t = " ".join((text or "").split())
    t = re.sub(r",?\s*(USA|U\.S\.A\.|United States|US)$", "", t).strip(" .")
    m = re.fullmatch(r"([A-Za-z .'-]+?),\s*([A-Za-z .]+)", t)
    if not m:
        return "", ""
    state = m.group(2).strip()
    state = STATES.get(state, state if state in _CODES else "")
    return (m.group(1).strip(), state) if state else ("", "")
