"""Every public page of the marketplace reads "Page · Site" in its <title>
and gets one breadcrumb, the shell's, that names each level the way the nav
does. The pages name only themselves; the theme's shell adds the site name.
The rehearsal found "auth · Marketplace", "Product lines · Marketplace" and
an in-page "Marketplace / auth" trail under the shell's own.
"""

import copy
import re

import pytest

SEP = " · "


@pytest.fixture
def deep_trail(test_app, test_client):
    """The default breadcrumb mode, "deep", whatever the product or an
    earlier test configured, so the trail is always drawn on these pages."""
    from splent_framework.services.service_locator import service_proxy

    had = "SITE_BREADCRUMBS" in test_app.config
    old = test_app.config.get("SITE_BREADCRUMBS")
    test_app.config["SITE_BREADCRUMBS"] = "deep"
    with test_app.app_context():
        service_proxy("SettingsService").set("site_breadcrumbs", "deep")
    yield
    if had:
        test_app.config["SITE_BREADCRUMBS"] = old
    else:
        test_app.config.pop("SITE_BREADCRUMBS", None)


@pytest.fixture
def self_named(stub_index):
    """A feature called like the section it lives in: the marketplace
    feature's own sheet is /marketplace/marketplace."""
    feature = copy.deepcopy(stub_index["features"][0])
    feature.update(
        id="splent-io/splent_feature_marketplace",
        repo="splent_feature_marketplace",
        short="marketplace",
    )
    stub_index["features"].append(feature)
    return stub_index


def _page(test_client, path):
    response = test_client.get(path)
    assert response.status_code == 200, path
    return response.get_data(as_text=True)


def _title(page):
    return re.search(r"<title>(.*?)</title>", page, re.S).group(1).strip()


def _site(page):
    return re.search(r'<meta property="og:site_name" content="([^"]*)"', page).group(1)


def _trail(page):
    """(label, link) for every crumb after Home; link is None on text."""
    match = re.search(r'<ol class="breadcrumb-trail">(.*?)</ol>', page, re.S)
    assert match, "the shell drew no breadcrumb trail"
    crumbs = []
    for item in re.findall(r"<li[^>]*>(.*?)</li>", match.group(1), re.S):
        href = re.search(r'<a[^>]*href="([^"]*)"', item)
        label = " ".join(re.sub(r"<[^>]+>", " ", item).split())
        crumbs.append((label, href.group(1) if href else None))
    return crumbs[1:]


@pytest.mark.parametrize(
    "path, name",
    [
        ("/marketplace", "Marketplace"),
        ("/marketplace/spls", "Product lines"),
        ("/marketplace/publish", "Publish your feature"),
        ("/marketplace/events", "events"),
    ],
)
def test_every_page_is_titled_page_then_site(test_client, stub_index, path, name):
    page = _page(test_client, path)
    site = _site(page)

    assert _title(page) == f"{name}{SEP}{site}"


def test_a_feature_page_has_one_trail_naming_its_section(
    test_client, stub_index, deep_trail
):
    page = _page(test_client, "/marketplace/events")

    assert "store-crumbs" not in page
    assert page.count('class="block block-breadcrumb"') == 1
    assert _trail(page) == [("Marketplace", "/marketplace"), ("events", None)]


def test_product_lines_trail_has_no_site_suffix(test_client, stub_index, deep_trail):
    trail = _trail(_page(test_client, "/marketplace/spls"))

    assert trail == [("Marketplace", "/marketplace"), ("Product lines", None)]


def test_a_feature_named_like_the_section_keeps_the_way_back(
    test_client, self_named, deep_trail
):
    """/marketplace/marketplace read 'Home > Marketplace' with no link, as if
    the reader were on the list itself."""
    page = _page(test_client, "/marketplace/marketplace")

    assert _trail(page) == [("Marketplace", "/marketplace"), ("marketplace", None)]
    assert _title(page) == f"marketplace{SEP}{_site(page)}"
