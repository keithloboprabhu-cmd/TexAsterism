from wildcatter.export import live_site


def test_a_lapsed_domain_is_never_linked():
    gone = {"gone.example": "gambling site"}
    assert live_site("https://www.gone.example/about", gone) is None
    assert live_site("gone.example", gone) is None
    assert live_site("https://notgone.example", gone) == "https://notgone.example"
    assert live_site(None, gone) is None
