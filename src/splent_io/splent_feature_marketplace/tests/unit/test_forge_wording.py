"""The catalog names the forge it actually uses, never GitHub by habit.

The rehearsal of the marketplace found the feature sheet saying 'Source:
github' beside a repository link to git.splent.io, and the publishing page
telling developers to release 'on your own GitHub' and to add 'your GitHub
organisation', left over from before the move to the Forgejo forge. 'github'
is the index's word for "read from a released tag on a remote forge", not
something to show a reader.
"""

from pathlib import Path

import pytest
from flask import Flask
from flask_babel import Babel

from splent_io.splent_feature_marketplace import routes

TEMPLATES = Path(__file__).resolve().parents[2] / "templates" / "marketplace"
INDEX_URL = "https://git.splent.io/splent-io/splent_index/raw/branch/main/index.json"


@pytest.fixture()
def request_context():
    app = Flask(__name__)
    Babel(app)
    with app.test_request_context():
        yield


# ── The Source row of a feature sheet ──────────────────────────────────


def test_a_released_feature_names_the_forge_it_comes_from(request_context):
    feature = {"source": "github"}
    url = "https://git.splent.io/splent-io/splent_feature_auth"

    assert routes.source_label(feature, url) == "git.splent.io"


def test_another_forge_is_named_as_it_is(request_context):
    feature = {"source": "github"}
    url = "https://git.example.org/acme/splent_feature_auth"

    assert routes.source_label(feature, url) == "git.example.org"


def test_a_local_build_says_so(request_context):
    feature = {"source": "workspace"}
    url = "https://git.splent.io/splent-io/splent_feature_auth"

    assert routes.source_label(feature, url) == "Local workspace"


def test_no_source_means_no_row(request_context):
    assert routes.source_label({}, "https://git.splent.io/a/b") is None


# ── The registry the publishing page links to ──────────────────────────


def test_the_registry_is_the_repository_the_index_is_served_from():
    assert routes.index_repository(INDEX_URL, "git.splent.io") == (
        "https://git.splent.io/splent-io/splent_index",
        "splent-io/splent_index",
    )


def test_a_private_index_points_at_its_own_registry():
    url = "https://git.example.org/acme/acme_index/raw/branch/main/index.json"

    assert routes.index_repository(url, "git.example.org") == (
        "https://git.example.org/acme/acme_index",
        "acme/acme_index",
    )


def test_an_index_not_served_from_a_forge_falls_back_to_the_configured_one():
    assert routes.index_repository(
        "https://cdn.example.org/index.json", "git.example.org"
    ) == ("https://git.example.org/splent-io/splent_index", "splent-io/splent_index")


def test_the_forge_host_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("SPLENT_FORGE_HOST", "git.example.org")
    assert routes.forge_host() == "git.example.org"
    monkeypatch.delenv("SPLENT_FORGE_HOST")
    assert routes.forge_host() == "git.splent.io"


# ── No GitHub left in what a reader sees ───────────────────────────────


@pytest.mark.parametrize("template", ["publish.html", "detail.html"])
def test_no_template_names_github(template):
    assert "github" not in (TEMPLATES / template).read_text().lower()


def test_the_feature_sheet_shows_the_label_not_the_raw_source():
    text = (TEMPLATES / "detail.html").read_text()

    assert "{{ feature.source }}" not in text
    assert "source_label" in text
