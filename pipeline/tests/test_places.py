from wildcatter import places, places_web


def test_homes_are_not_published():
    for s in ["4212 Oak Hollow Dr", "900 Red River St Apt 4", "PO Box 120", "1500 Lamar Blvd #1204", "77 Maple Lane", "801 Main St Unit 5", "1321 Upland Drive, Pmb 10664",
              "823 Congress Ave, Suite 150-1964", "7301 RR 620 N, Ste 155, Box 356", "C/O Capstreet, 1001 Louisiana, Suite 3200"]:
        assert not places.reads_as_business(s), s


def test_offices_are_published():
    for s in ["600 Congress Ave Suite 1400", "2450 Holcombe Blvd, Ste X", "11500 Alterra Pkwy, Floor 2", "100 Research Forest"]:
        assert places.reads_as_business(s), s
    assert places.reads_as_business("701 Brazos St", shared_by=3)
    assert not places.reads_as_business("3316 Saint Johns Drive", shared_by=3)
    assert not places.reads_as_business("4024 Example Drive", shared_by=40)        # many filings from one house


def test_filing_addresses_are_never_shown_as_current():
    assert not places.current({"source": "SEC Form D filing", "as_of": "2026q3"})
    assert places.current({"source": "Organisation's website", "source_url": "https://example.org/contact"})
    assert not places.current({"source": "Published office address", "source_url": "https://www.sec.gov/Archives/edgar/data/1884989/000188498921000001/primary_doc.xml"})
    assert places.NEVER.search("3723 Greenville Ave STE 54779")


def test_mail_drops_and_houses_found_by_the_checks():
    for s in ["9901 Brodie Lane, Ste 160 PMB1470", "1606 Headway Cir., Ste 9470", "9901 Brodie Lane, Ste 160, No. 1357"]:
        assert places.NEVER.search(s), s
    assert places.house_like("6109 Turtle Point Drive")
    assert not places_web.looks_like_business({"street": "317 North Montclair Ave"}, is_firm=False, shared=1)


def test_a_missing_zip_prints_nothing():
    assert places.address_line({"street": "600 Congress Ave", "city": "Austin", "zip": float("nan")}) == "600 Congress Ave, Austin"


def test_one_firm_under_two_sources_is_one_tenant():
    rows = [{"kind": "cik", "key": "1", "org": "acme", "street": "12 Elm St", "zip": "78701"},
            {"kind": "name", "key": "acme", "org": "acme", "street": "12 Elm St", "zip": "78701"},
            {"kind": "adviser", "key": "acme llc", "org": "acme", "street": "12 Elm St", "zip": "78701"}]
    assert places.keep_business(rows) == []


def test_website_addresses():
    html = "<footer>Acme Robotics<br>4301 Bull Creek Rd, Suite 100<br>Austin, TX 78731</footer>"
    assert places_web.addresses_in(html) == [("4301 Bull Creek Rd, Suite 100", "Austin", "78731")]
    assert not places_web.looks_like_business({"street": "18 Quiet Cove"}, is_firm=False, shared=1)


def test_an_address_must_agree_with_the_record():
    row = {"city": "Austin", "lat": 30.27, "lon": -97.74}
    assert places._near(row, "Austin", None, None)
    assert not places._near(row, "Houston", 29.76, -95.37)


def test_researched_addresses_are_sourced_and_allowed():
    from wildcatter.fetch import Fetcher
    for r in places.from_curated():
        assert r["source_url"].startswith("http") and not Fetcher.denied(r["source_url"]), r["key"]
        assert not places.NEVER.search(r["street"]), (r["key"], r["street"])
