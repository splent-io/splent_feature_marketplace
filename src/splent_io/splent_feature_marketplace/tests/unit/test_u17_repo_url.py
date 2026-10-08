"""The repository link falls back to the CLI's default forge, git.splent.io.

Entries built with marketplace:index --local carry no forge URL, and the
fallback used to point every one of them at github.com.
"""

from splent_io.splent_feature_marketplace import routes


def _feature(github=None):
    return {"org": "splent-io", "repo": "splent_feature_events", "github": github}


def test_detail_repo_url_defaults_to_forge(monkeypatch):
    monkeypatch.delenv("SPLENT_FORGE_HOST", raising=False)
    assert (
        routes.repo_url_for(_feature())
        == "https://git.splent.io/splent-io/splent_feature_events"
    )


def test_detail_repo_url_uses_the_configured_forge(monkeypatch):
    monkeypatch.setenv("SPLENT_FORGE_HOST", "git.example.org")
    assert (
        routes.repo_url_for(_feature())
        == "https://git.example.org/splent-io/splent_feature_events"
    )


def test_an_explicit_url_wins(monkeypatch):
    monkeypatch.delenv("SPLENT_FORGE_HOST", raising=False)
    url = "https://git.splent.io/splent-io/splent_feature_events"
    assert routes.repo_url_for(_feature({"url": url})) == url
    assert routes.repo_url_for(_feature(url)) == url
