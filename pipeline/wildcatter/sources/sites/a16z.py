"""Andreessen Horowitz (Menlo Park) portfolio: the page embeds its company list as a
JavaScript array (window.a16z_portfolio_companies). No company locations are given."""
import html as htmllib
import json

KIND = "portfolio"
SLUG = "a16z"
URLS = ["https://a16z.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    marker = "window.a16z_portfolio_companies = "
    data, _ = json.JSONDecoder().raw_decode(html[html.index(marker) + len(marker):])
    out = []
    for c in data:
        exited = bool(c.get("acquirer") or c.get("ticker_symbol") or c.get("exit_date"))
        web = (c.get("web") or "").strip()
        out.append({"company_name": htmllib.unescape(str(c.get("title") or "")).strip(),
                    "company_url": web if web.startswith("http") else "",
                    "status": "exited" if exited else "unknown"})
    return out
