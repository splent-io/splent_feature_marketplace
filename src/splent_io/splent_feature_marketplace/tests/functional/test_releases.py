"""The releases of a product line: what each has, and who follows it."""

import html as html_lib
import re

import pytest

PAGE = "/marketplace/spls/cms_spl/releases"


def _feature(short, version):
    return {"short": short, "package": f"splent_feature_{short}", "version": version}


def _product(name, release=None):
    spl = {"name": "cms_spl", "doi": "", "version": "2"}
    if release:
        spl["release"] = release
    return {"name": name, "version": "v0.1.0", "spl": spl, "features": []}


@pytest.fixture()
def released(stub_index):
    stub_index["spls"][0]["releases"] = [
        {
            "version": "1.1.0",
            "date": "2026-12-29",
            "framework": "1.47.0",
            "features": [
                {**_feature("auth", "v1.0.1"), "since": "1.1.0"},
                _feature("unlisted", "v0.1.0"),
            ],
            "changes": {
                "bump": "minor",
                "added": ["unlisted"],
                "removed": ["events"],
                "upgrades": [{"short": "auth", "from": "v1.0.0", "to": "v1.0.1"}],
            },
        },
        {
            "version": "1.0.0",
            "features": [_feature("auth", "v1.0.0"), _feature("events", "v1.1.0")],
            "changes": None,
        },
    ]
    stub_index["products"] = [
        _product("ahead", "1.1.0"),
        _product("late", "1.0.0"),
        _product("loose"),
    ]
    return stub_index


def _articles(page):
    return re.findall(r'<article class="mkrel__item".*?</article>', page, re.S)


def _text(page):
    return " ".join(html_lib.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def test_each_release_says_what_changed_and_who_is_on_it(test_client, released):
    page = test_client.get(PAGE).get_data(as_text=True)
    newest, first = _articles(page)
    text = _text(newest)
    assert "1.1.0 Newest 2026-12-29" in text
    assert "auth v1.0.0 → v1.0.1" in text
    assert "No longer in the line events" in text
    assert "auth v1.0.1, since 1.1.0" in text
    assert "splent product:upgrade cms_spl" in text
    assert "/marketplace/products/ahead" in newest
    assert "/marketplace/products/late" not in newest
    assert "The first release of the line." in _text(first)
    assert "/marketplace/products/late" in first
    after = page.split("</article>")[-1]
    assert "/marketplace/products/loose" in after


def test_a_feature_out_of_the_catalog_has_no_link(test_client, released):
    page = test_client.get(PAGE).get_data(as_text=True)
    assert 'href="/marketplace/unlisted"' not in page


def test_the_lines_page_leads_to_the_releases(test_client, released):
    page = test_client.get("/marketplace/spls").get_data(as_text=True)
    assert f'href="{PAGE}"' in page
    assert "Release 1.1.0" in page


def test_a_product_says_the_release_it_follows(test_client, released):
    late = test_client.get("/marketplace/products/late").get_data(as_text=True)
    assert f'href="{PAGE}#release-1.0.0"' in late
    assert "the newest is 1.1.0" in late
    ahead = test_client.get("/marketplace/products/ahead").get_data(as_text=True)
    assert "the newest is" not in ahead


def test_an_index_without_releases_changes_nothing(test_client, stub_index):
    assert PAGE not in test_client.get("/marketplace/spls").get_data(as_text=True)
    page = test_client.get(PAGE)
    assert page.status_code == 200
    assert "This line has no releases yet." in page.get_data(as_text=True)


def test_an_unknown_line_is_a_404(test_client, stub_index):
    assert test_client.get("/marketplace/spls/nope/releases").status_code == 404


@pytest.mark.parametrize("releases", ["x", [None, {}, {"version": 3}], {"a": 1}])
def test_a_malformed_index_does_not_break_the_page(test_client, stub_index, releases):
    stub_index["spls"][0]["releases"] = releases
    assert test_client.get(PAGE).status_code == 200
