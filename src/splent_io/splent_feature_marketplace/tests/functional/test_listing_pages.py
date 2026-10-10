"""The catalogue, the product lines and the publishing page.

Counts agree with their number, a search keeps the hero short, every fold
shows its chevron, a line's rules read as plain sentences, and the
publishing page no longer says product lines need no account.
"""

import re


def _html(response):
    assert response.status_code == 200
    return response.get_data(as_text=True)


CHEVRON = '<polyline points="6 9 12 15 18 9"></polyline>'


def test_one_result_is_one_feature(test_client, stub_index):
    html = _html(test_client.get("/marketplace?q=smtp"))
    line = re.search(r'<p class="store-resultline">(.*?)</p>', html, re.S).group(1)
    assert "1 feature" in line
    assert "1 features" not in line


def test_several_results_are_features(test_client, stub_index):
    html = _html(test_client.get("/marketplace"))
    assert "3 features" in html


def test_a_search_keeps_the_hero_to_the_search_box(test_client, stub_index):
    browsing = _html(test_client.get("/marketplace"))
    assert "store-hero--searching" not in browsing
    assert "store-hero__subtitle" in browsing
    assert "store-hero__stats" in browsing

    for query in ("?q=smtp", "?archetype=light", "?category=content"):
        searching = _html(test_client.get("/marketplace" + query))
        assert "store-hero--searching" in searching, query
        assert "store-hero__subtitle" not in searching, query
        assert "store-hero__stats" not in searching, query


def test_the_card_does_not_repeat_the_version_of_its_pill(test_client, stub_index):
    html = _html(test_client.get("/marketplace?q=events"))
    meta = re.search(r'<div class="store-card__meta">(.*?)</div>', html, re.S).group(1)
    assert "1.2.0" not in meta


def test_every_fold_of_a_product_line_has_a_chevron(test_client, stub_index):
    html = _html(test_client.get("/marketplace/spls"))
    summaries = re.findall(r"<summary.*?</summary>", html, re.S)
    assert summaries
    assert all(CHEVRON in summary for summary in summaries)


def test_a_lines_rules_read_as_sentences(test_client, stub_index):
    stub_index["spls"][0]["model"]["constraints"] = [
        ["events", "theme"],
        ["session_redis", "redis"],
    ]
    html = _html(test_client.get("/marketplace/spls"))
    rules = re.search(
        r'<ul class="store-fold__body store-rules">(.*?)</ul>', html, re.S
    )
    assert rules is not None
    text = " ".join(re.sub(r"<[^>]+>", " ", rules.group(1)).split())
    assert "events needs theme" in text
    assert "session_redis needs redis" in text


def test_a_line_without_rules_has_no_rules_fold(test_client, stub_index):
    html = _html(test_client.get("/marketplace/spls"))
    assert "store-rules" not in html


def test_each_line_has_an_anchor_the_feature_sheet_can_link(test_client, stub_index):
    html = _html(test_client.get("/marketplace/spls"))
    assert 'id="spl-cms_spl"' in html


def test_publishing_a_product_line_needs_an_account(test_client, stub_index):
    html = _html(test_client.get("/marketplace/publish"))
    assert "None needed" not in html
    assert "Publish a product line" in html
    assert "splent login" in html
    assert "splent spl:publish" in html
    assert "An account here" in html


def test_a_link_icon_is_glued_to_its_last_word(test_client, stub_index):
    html = _html(test_client.get("/marketplace/publish"))
    link = re.search(
        r'<a href="https://docs\.splent\.io/marketplace/publishing"[^>]*>(.*?)</a>',
        html,
        re.S,
    ).group(1)
    assert '<span class="store-nowrap">&nbsp;<svg' in link


def _with_groups(stub_index):
    features = stub_index["spls"][0]["model"]["features"]
    features.update(
        {
            "session_filesystem": {
                "presence": "mandatory",
                "group": "session",
                "group_kind": "alternative",
            },
            "session_redis": {
                "presence": "mandatory",
                "group": "session",
                "group_kind": "alternative",
            },
            "cloudflare": {
                "presence": "optional",
                "group": "captcha",
                "group_kind": "alternative",
            },
            "recaptcha": {
                "presence": "optional",
                "group": "captcha",
                "group_kind": "alternative",
            },
        }
    )


def test_a_mandatory_alternative_group_says_exactly_one(test_client, stub_index):
    _with_groups(stub_index)
    html = _html(test_client.get("/marketplace/spls"))
    assert "choose exactly one" in html


def test_an_optional_alternative_group_says_one_at_most(test_client, stub_index):
    """The captcha group of cms_spl is optional: a product may have no captcha.
    It used to say "choose exactly one"."""
    _with_groups(stub_index)
    html = _html(test_client.get("/marketplace/spls"))
    captcha = re.search(r"captcha.*?store-fold__hint\">([^<]+)<", html, re.S)
    assert captcha is not None and captcha.group(1).strip() == "choose one at most"
