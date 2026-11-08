"""
Functional tests for splent_feature_marketplace.

Functional tests use Flask's test client to exercise full HTTP
request/response cycles. The MarketplaceService index is patched with the
sample index (see tests/conftest.py) so no network access happens.
"""

import re


def _html(response):
    return response.data.decode("utf-8")


# ── GET /marketplace ──────────────────────────────────────────────────────


def test_index_lists_all_features(test_client, stub_index):
    response = test_client.get("/marketplace")
    assert response.status_code == 200
    html = _html(response)
    assert 'href="/marketplace/events"' in html
    assert 'href="/marketplace/mail"' in html
    assert 'href="/marketplace/theme"' in html
    assert "Talks, workshops and competitions for the campus" in html


def test_index_filters_by_query(test_client, stub_index):
    response = test_client.get("/marketplace?q=smtp")
    assert response.status_code == 200
    html = _html(response)
    assert 'href="/marketplace/mail"' in html
    assert 'href="/marketplace/events"' not in html


def test_index_filters_by_archetype(test_client, stub_index):
    response = test_client.get("/marketplace?archetype=light")
    assert response.status_code == 200
    html = _html(response)
    assert 'href="/marketplace/theme"' in html
    assert 'href="/marketplace/events"' not in html
    assert 'href="/marketplace/mail"' not in html


def test_index_filters_by_category(test_client, stub_index):
    response = test_client.get("/marketplace?category=infrastructure")
    assert response.status_code == 200
    html = _html(response)
    assert 'href="/marketplace/mail"' in html
    assert 'href="/marketplace/theme"' not in html


# ── GET /marketplace/<short> ──────────────────────────────────────────────


def test_detail_shows_contract_and_install_command(test_client, stub_index):
    response = test_client.get("/marketplace/events")
    assert response.status_code == 200
    html = _html(response)
    # The command is drawn one argument per span so it wraps between words;
    # what the Copy button takes is the code element's text.
    code = re.search(r'<code id="mk-install-cmd">(.*?)</code>', html, re.S).group(1)
    text = " ".join(re.sub(r"<[^>]+>", "", code).split())
    assert text == "splent feature:install splent-io/splent_feature_events"
    assert "EventsService" in html
    assert "Event" in html
    assert "/events/&lt;slug&gt;" in html or "/events/<slug>" in html
    # Published on PyPI and linked to its repository.
    assert "https://github.com/splent-io/splent_feature_events" in html


def test_detail_shows_dependencies_and_used_by(test_client, stub_index):
    response = test_client.get("/marketplace/mail")
    assert response.status_code == 200
    html = _html(response)
    # Hard dependency, soft dependency ("works better with") and used_by
    # chips. None of the three is published in the sample index, so each is
    # an unlinked chip marked external instead of a link to a 404.
    for short in ("auth", "settings", "contact"):
        assert f'href="/marketplace/{short}"' not in html
        assert f'{short}<span class="store-chip-link__ext">' in html
    assert "MAIL_HOST" in html


def test_a_dependency_published_in_the_index_links_to_its_sheet(
    test_client, stub_index
):
    mail = next(f for f in stub_index["features"] if f["short"] == "mail")
    mail["requires"]["features"] = ["events"]
    html = _html(test_client.get("/marketplace/mail"))
    assert 'href="/marketplace/events"' in html


def test_detail_unknown_short_returns_404(test_client, stub_index):
    response = test_client.get("/marketplace/does_not_exist")
    assert response.status_code == 404


def test_detail_tolerates_feature_without_contract_keys(
    test_client, sample_index, monkeypatch
):
    """An index entry without provides/requires/tags/used_by (the index is
    remote, unvalidated JSON) must render a degraded sheet, never a 500."""
    import splent_io.splent_feature_marketplace.services as services

    events = sample_index["features"][0]
    for key in ("provides", "requires", "tags", "used_by"):
        events.pop(key, None)
    # Serve through the real _load_index so normalization kicks in.
    monkeypatch.setattr(
        services.MarketplaceService, "_read_local", lambda self: sample_index
    )

    response = test_client.get("/marketplace/events")
    assert response.status_code == 200
    html = _html(response)
    assert "This feature declares no public contract surface." in html
    assert "No hard dependencies." in html

    # The grid also renders fine with the degraded entry.
    assert test_client.get("/marketplace").status_code == 200


# ── GET /marketplace/spls ─────────────────────────────────────────────────


def test_spls_page_shows_groups_and_features(test_client, stub_index):
    response = test_client.get("/marketplace/spls")
    assert response.status_code == 200
    html = _html(response)
    assert "cms_spl" in html
    # Collapsible blocks with counts replaced the uvl filename badge.
    assert "store-fold" in html
    assert "Always included" in html
    # Features published in the index link to their detail page.
    assert 'href="/marketplace/theme"' in html
    assert 'href="/marketplace/events"' in html
    # Model features absent from the index (only referenced by the SPL, e.g.
    # published on GitHub/PyPI but not indexed) render as unlinked chips
    # marked "external" instead of pointing to a 404.
    assert 'href="/marketplace/session_filesystem"' not in html
    assert 'href="/marketplace/session_redis"' not in html
    assert "session_filesystem" in html
    assert "session_redis" in html
    assert "store-chip-link--external" in html


# ── GET /marketplace/publish ──────────────────────────────────────────────


def test_publish_page_explains_the_login_and_release_flow(test_client, stub_index):
    response = test_client.get("/marketplace/publish")
    assert response.status_code == 200
    html = _html(response)
    assert "Publish your feature" in html
    # Sign in once, release, and the release lists it: no pull request.
    assert "splent login" in html
    assert "splent feature:release" in html
    assert "lists the feature in this marketplace" in html
    assert "registry.toml" not in html
    assert "https://docs.splent.io/marketplace/publishing" in html


def test_publish_page_does_not_name_github(test_client, stub_index):
    app = test_client.application
    previous = app.config.get("SPLENT_FORGE_HOST")
    app.config["SPLENT_FORGE_HOST"] = "git.example.org"
    try:
        html = _html(test_client.get("/marketplace/publish"))
    finally:
        app.config["SPLENT_FORGE_HOST"] = previous
    assert "github" not in html.lower()


def test_a_feature_sheet_names_where_its_code_is(test_client, stub_index):
    # events is a workspace entry in the sample index.
    html = _html(test_client.get("/marketplace/events"))
    assert "Local workspace" in html


def _on_another_host(index):
    """Move mail to GitHub, the way a third-party feature is indexed."""
    mail = next(f for f in index["features"] if f["short"] == "mail")
    mail.update(
        source="forge",
        host="github.com",
        ref="github.com/acme/splent_feature_mail",
        org="acme",
        repository={"url": "https://github.com/acme/splent_feature_mail"},
    )
    mail.pop("github", None)


def test_a_feature_on_another_host_says_so_everywhere(test_client, stub_index):
    _on_another_host(stub_index)
    html = _html(test_client.get("/marketplace/mail"))
    assert "github.com/acme/splent_feature_mail</a>" in html
    code = re.search(r'<code id="mk-install-cmd">(.*?)</code>', html, re.S).group(1)
    words = " ".join(re.sub(r"<[^>]+>", "", code).split())
    assert words == "splent feature:install github.com/acme/splent_feature_mail"
    listing = _html(test_client.get("/marketplace"))
    assert "github.com" in listing


def test_two_hosts_with_one_short_name_each_open_their_own_sheet(
    test_client, stub_index
):
    import copy

    ours = next(f for f in stub_index["features"] if f["short"] == "mail")
    theirs = copy.deepcopy(ours)
    stub_index["features"].append(theirs)
    theirs.update(
        source="forge",
        host="github.com",
        ref="github.com/acme/splent_feature_mail",
        org="acme",
        description="Mail from somewhere else",
        repository={"url": "https://github.com/acme/splent_feature_mail"},
    )
    theirs.pop("github", None)

    listing = _html(test_client.get("/marketplace"))
    assert 'href="/marketplace/github.com/acme/splent_feature_mail"' in listing
    assert f'href="/marketplace/{ours["id"]}"' in listing
    html = _detail(test_client, "github.com/acme/splent_feature_mail")
    assert "Mail from somewhere else" in html
    assert "Mail from somewhere else" not in _detail(test_client, ours["id"])


def test_a_unique_short_name_keeps_its_short_link(test_client, stub_index):
    listing = _html(test_client.get("/marketplace"))
    assert 'href="/marketplace/events"' in listing


def test_spl_names_link_to_their_page_when_the_registry_is_installed(
    test_client, stub_index
):
    installed = "spl_registry.detail" in test_client.application.view_functions
    html = _html(test_client.get("/marketplace/spls"))
    assert ('href="/marketplace/spls/cms_spl"' in html) is installed


def test_publish_is_not_swallowed_by_the_detail_route(test_client, stub_index):
    # /marketplace/<short> would 404 on an unknown short; the static rule
    # must win over the converter rule for "publish".
    response = test_client.get("/marketplace/publish")
    assert response.status_code == 200
    assert "Publish your feature" in _html(response)


# ── distribution state, git tag and PyPI are independent ──────────────────


def _detail(test_client, short):
    response = test_client.get(f"/marketplace/{short}")
    assert response.status_code == 200
    return _html(response)


def test_a_feature_on_pypi_shows_its_published_version(test_client, stub_index):
    html = _detail(test_client, "events")
    assert "v1.2.0" in html
    # The PyPI row, not the "Not published in this index yet" title of an
    # external chip elsewhere on the sheet.
    assert '<span class="store-muted">Not published</span>' not in html


def test_a_feature_without_pypi_says_so(test_client, stub_index):
    """The regression: pypi is a dict, and {'published': false} is truthy, so
    every feature claimed to be on PyPI."""
    html = _detail(test_client, "mail")
    assert "Not published" in html
    assert "A production build resolves features from PyPI" in html


def test_a_released_but_unpublished_feature_is_not_claimed_as_published(
    test_client, monkeypatch, sample_index
):
    from splent_io.splent_feature_marketplace.services import MarketplaceService

    degraded = dict(sample_index)
    degraded["features"] = [
        dict(
            f,
            pypi={"published": False, "latest": None, "has_current": False},
        )
        for f in sample_index["features"]
    ]
    monkeypatch.setattr(MarketplaceService, "_read_local", lambda self: degraded)

    html = _detail(test_client, "events")
    assert "Not published" in html

    grid = _html(test_client.get("/marketplace"))
    assert "source only" in grid


def test_pypi_behind_the_tag_is_flagged(test_client, monkeypatch, sample_index):
    from splent_io.splent_feature_marketplace.services import MarketplaceService

    behind = dict(sample_index)
    behind["features"] = [
        dict(f, pypi={"published": True, "latest": "0.9.0", "has_current": False})
        if f["short"] == "events"
        else f
        for f in sample_index["features"]
    ]
    monkeypatch.setattr(MarketplaceService, "_read_local", lambda self: behind)

    html = _detail(test_client, "events")
    assert "behind" in html
    assert "0.9.0" in html
