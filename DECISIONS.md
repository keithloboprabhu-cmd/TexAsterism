# Decisions

1. **Texas HQ from public addresses.** Location comes from stated HQ, investor or program listing, award address, then filing address, in that order. Map points are ZIP or city centroids only.
2. **Form D is for raises only.** Amendments share the SEC file number and count once. Offerings with nothing sold are not raises. Convertibles count as equity; debt-only is debt; merger consideration is not a raise.
3. **Form D alone is weak evidence of a startup.** Such a company is tracked only if it is in a venture-typical industry group or was incorporated within five years of filing, is not a partnership or fund-like name, and did not report revenue over $100M. It is labelled LIKELY at best.
4. **Public companies** are flagged from SEC's company_tickers.json. A ticker listing is not dated, so no exit date is shown from it.
5. **Companies with no stated location** that appear in a Texas program are UNCONFIRMED and left out of totals.
6. **Investor profiles** come from the firm's own site or its SEC Form ADV entry (Texas advisers with venture funds). Out-of-state advisers are not added without a Texas link.
7. **No split cheques.** Round size is stored once; investors are credited with participation only.
8. **SEC contact email** is read from `SEC_CONTACT_EMAIL` and never committed. The scheduled refresh will need it as a repository secret.
9. **Census population** uses the Vintage 2024 estimates file because the Census API now requires a key.
10. **Map base** uses OpenFreeMap tiles when reachable and draws without them otherwise.
11. **Bare names from out-of-state lists** (no city, no domain) merge only on an exact name of 8+ letters. A sample under the looser rule showed about 1 in 10 wrong.
12. **Robots rules are applied per company, not per host.** The Lightspeed list was dropped: its main domain disallows the page, even though a second domain allows it.
13. **Private equity is not venture.** PE and lender portfolios hold many established businesses, so they do not make a company a startup; PE firms are listed separately from venture investors.
14. **News deal dates are shown to the month.** A check found collectors often used the publication date as the deal date.
15. **News rounds with no stated security** ("raised $5M", "in a filing") count as equity, as Form D offerings do, unless debt, grant or tax equity is mentioned.
16. **Out-of-state investor headquarters** also come from SEC Form ADV, by exact firm-name match against names other sources already use, and only when the matching advisers agree on one location.
17. **gov.texas.gov awards are used** by the owner's decision (6 Semiconductor Innovation Fund rows). The site blocks AI crawlers by name in robots.txt, though it allows our fetcher's own agent string; future collection from it needs the same judgment.
