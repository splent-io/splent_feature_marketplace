"""The publish and product lines pages follow what the product configures.

The publish page links the registry of the index this product reads, on the
forge it names, and a product line's name leads to its page when the product
installs spl_registry. The rehearsal found the names unlinked, so the pages
with releases and DOIs could not be reached from the list.
"""

from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import Flask
from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader

from splent_io.splent_feature_marketplace import routes

TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
SHELL = (
    "<title>{% block title %}{% endblock %}</title>"
    "{% block hero %}{% endblock %}{% block content %}{% endblock %}"
)


@pytest.fixture()
def env():
    environment = Environment(
        loader=ChoiceLoader(
            [FileSystemLoader(str(TEMPLATES)), DictLoader({"public_base.html": SHELL})]
        ),
        autoescape=True,
    )
    environment.globals["_"] = lambda text, **values: text % values if values else text
    environment.globals["url_for"] = lambda endpoint, **_: "/" + endpoint
    return environment


def test_the_products_config_outranks_the_environment(monkeypatch):
    monkeypatch.setenv("SPLENT_FORGE_HOST", "git.from-env.org")
    app = Flask(__name__)
    app.config["SPLENT_FORGE_HOST"] = "git.example.org"
    with app.app_context():
        assert routes.forge_host() == "git.example.org"


def test_the_publish_page_links_the_configured_registry(env):
    page = env.get_template("marketplace/publish.html").render(
        forge="git.example.org",
        registry_url="https://git.example.org/acme/acme_index",
        registry_label="acme/acme_index",
    )

    assert 'href="https://git.example.org/acme/acme_index"' in page
    assert "registry.toml in acme/acme_index" in page
    assert "your organisation or repository on git.example.org" in page
    assert "git.splent.io" not in page
    assert "github" not in page.lower()


def _spls(env, detail_url):
    spl = {
        "name": "cms_spl",
        "description": "",
        "mandatory": [],
        "optional": [],
        "groups": {},
        "configure_url": None,
        "detail_url": detail_url,
    }
    return env.get_template("marketplace/spls.html").render(
        spls=[spl], site=SimpleNamespace(name="Marketplace")
    )


def test_a_line_name_links_to_its_page_when_the_registry_has_one(env):
    page = _spls(env, "/marketplace/spls/cms_spl")

    assert '<a href="/marketplace/spls/cms_spl">cms_spl</a>' in page


def test_a_line_name_is_plain_text_without_a_registry(env):
    page = _spls(env, None)

    assert 'href="/marketplace/spls/cms_spl"' not in page
    assert "cms_spl" in page


def test_the_detail_link_exists_only_when_the_registry_is_installed():
    app = Flask(__name__)
    with app.test_request_context():
        assert routes.spl_detail_url("cms_spl") is None
    app.add_url_rule(
        "/marketplace/spls/<name>",
        endpoint="spl_registry.detail",
        view_func=lambda **_: "",
    )
    with app.test_request_context():
        assert routes.spl_detail_url("cms_spl") == "/marketplace/spls/cms_spl"


def test_the_install_command_keeps_each_argument_whole(env):
    """A plain command broke after the hyphen of 'splent-io/...' on a phone.
    Each argument is its own box, which the store skin keeps on one line."""
    macros = env.get_template("marketplace/_macros.html").module
    html = str(macros.command("splent feature:install splent-io/splent_feature_auth"))

    assert html == (
        '<span class="store-cmd">'
        '<span class="store-cmd__arg">splent</span> '
        '<span class="store-cmd__arg">feature:install</span> '
        '<span class="store-cmd__arg">'
        '<span class="store-cmd__part">splent-io/</span>'
        '<span class="store-cmd__part">splent_feature_auth</span>'
        "</span></span>"
    )


def test_a_long_package_breaks_after_its_slash_not_at_a_hyphen(env):
    """Too long for the side column, the argument broke into 'splent-' and
    'io/...'. Each side of the slash is a box of its own now, so the line
    breaks after the slash, and the copied text is the same."""
    import re

    macros = env.get_template("marketplace/_macros.html").module
    html = str(macros.command("splent feature:install splent-io/splent_feature_auth"))

    parts = re.findall(r'<span class="store-cmd__part">([^<]*)</span>', html)
    assert parts == ["splent-io/", "splent_feature_auth"]
    assert re.sub(r"<[^>]+>", "", html) == (
        "splent feature:install splent-io/splent_feature_auth"
    )


def test_the_detail_page_renders_the_install_command_as_arguments():
    text = (TEMPLATES / "marketplace" / "detail.html").read_text()
    assert "{{ mk.command(install_command) }}" in text
