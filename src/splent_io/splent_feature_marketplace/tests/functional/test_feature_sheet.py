"""The feature sheet tells a developer everything the index knows.

Commands as they are typed, the settings with their defaults, the
containers and ports, the extension points, what a refinement changes, the
framework and packages it needs, and the product lines that include it.
Each section comes from a part of the index entry that older indexes do not
have, so the same page is also rendered from a minimal entry, where those
sections are simply absent.
"""

import copy
import html as html_lib
import re

import pytest


def _html(response):
    assert response.status_code == 200
    return response.get_data(as_text=True)


def _text(fragment):
    return " ".join(html_lib.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def _command(fragment):
    """A command as the Copy button takes it: the text, tags dropped."""
    return " ".join(html_lib.unescape(re.sub(r"<[^>]+>", "", fragment)).split())


def _section(html, section_id):
    match = re.search(
        rf'<section class="store-section" id="{section_id}">(.*?)</section>',
        html,
        re.S,
    )
    return match.group(1) if match else None


@pytest.fixture()
def full_index(stub_index):
    """events with every part of a current index entry, and a refiner."""
    events = next(f for f in stub_index["features"] if f["short"] == "events")
    events["provides"]["commands"] = ["publish", "hello"]
    events["provides"]["commands_help"] = {
        "publish": {"usage": "SLUG [OPTIONS]", "help": "Publish an event now."},
        "hello": {"usage": "", "help": ""},
    }
    events["config"] = [
        {
            "key": "EVENTS_PAGE_SIZE",
            "default": "12",
            "required": False,
            "help": "Events shown per page.",
        },
        {
            "key": "EVENTS_FEED_TOKEN",
            "default": "",
            "required": True,
            "help": "Token of the calendar feed.",
        },
    ]
    events["requires"]["env_vars"] = ["EVENTS_PAGE_SIZE", "SPLENT_APP"]
    events["docker"] = {
        "services": ["splent_feature_events_worker"],
        "ports": ["${EVENTS_WORKER_HOST_PORT}:8080", "9100"],
        "volumes": ["events_data"],
        "networks": ["splent_network"],
        "build": True,
        "healthcheck": True,
        "depends_on": {"services": []},
    }
    events["provides"]["docker"] = ["docker-compose.dev.yml"]
    events["extensible"] = {
        "services": ["EventsService"],
        "templates": ["events/list.html"],
        "models": ["Event"],
        "hooks": ["layout.authenticated_sidebar", "events.detail.after"],
        "routes": True,
    }
    events["dependencies"] = [
        "splent_framework>=1.9.0",
        "markdown-it-py[linkify]>=3.0",
    ]
    refiner = copy.deepcopy(events)
    refiner.update(
        id="splent-io/splent_feature_talks",
        repo="splent_feature_talks",
        short="talks",
        description="Talks as a kind of event",
        config=[],
        docker=None,
        dependencies=[],
        refinement={
            "refines": "splent_feature_events",
            "extends": {"models": [{"target": "Event", "mixin": "TalkMixin"}]},
            "overrides": {
                "templates": [{"target": "events/list.html"}],
                "services": [
                    {"target": "EventsService", "replacement": "TalksService"}
                ],
            },
        },
    )
    refiner["provides"]["commands"] = []
    refiner["provides"]["commands_help"] = {}
    stub_index["features"].append(refiner)
    return stub_index


# ── a full, current entry ─────────────────────────────────────────────────


def test_commands_are_full_invocations_with_their_summary(test_client, full_index):
    html = _html(test_client.get("/marketplace/events"))
    commands = _section(html, "commands")
    assert commands is not None
    codes = [
        _command(code)
        for code in re.findall(r'<code id="mk-cmd-\d+">(.*?)</code>', commands, re.S)
    ]
    assert codes == [
        "splent feature:events publish SLUG [OPTIONS]",
        "splent feature:events hello",
    ]
    assert "Publish an event now." in commands
    # Each command has its own Copy button pointing at it.
    assert 'data-copy-target="mk-cmd-1"' in commands
    assert 'data-copy-target="mk-cmd-2"' in commands


def test_the_copy_buttons_are_the_frameworks(test_client, full_index):
    """The sheet had a copy script of its own on the same buttons the
    framework's data-copy-target handles, so one click was handled twice."""
    html = _html(test_client.get("/marketplace/events"))

    assert 'data-copy-target="mk-install-cmd"' in html
    assert "data-copied-label=" in html and "data-copy-label" in html
    assert "navigator.clipboard" not in html


def test_commands_left_the_provides_table(test_client, full_index):
    provides = _section(_html(test_client.get("/marketplace/events")), "provides")
    assert ">Commands<" not in provides
    assert "Hooks filled" in provides


def test_configuration_lists_defaults_and_marks_required_keys(test_client, full_index):
    configuration = _section(
        _html(test_client.get("/marketplace/events")), "configuration"
    )
    assert "Configuration" in configuration
    assert "EVENTS_PAGE_SIZE" in configuration
    assert ">12<" in configuration
    assert "Events shown per page." in configuration
    required = re.search(
        r'<tr class="is-required">(.*?)</tr>', configuration, re.S
    ).group(1)
    assert "EVENTS_FEED_TOKEN" in required
    assert "Required" in required
    # How a product changes them.
    assert "[tool.splent.config]" in configuration
    assert ".env.deploy" in configuration


def test_services_and_ports_show_the_containers(test_client, full_index):
    services = _section(_html(test_client.get("/marketplace/events")), "services")
    text = _text(services)
    assert "splent_feature_events_worker" in text
    assert "8080 on the host port set in EVENTS_WORKER_HOST_PORT" in text
    assert "9100" in text
    assert "events_data" in text
    assert "Built from the feature's own Dockerfile" in text
    assert "Declared" in text
    assert "docker-compose.dev.yml" in text


def test_a_development_feature_installs_with_dev_and_says_why(test_client, full_index):
    events = next(f for f in full_index["features"] if f["short"] == "events")
    events["env"] = "dev"
    html = _html(test_client.get("/marketplace/events"))
    code = re.search(r'<code id="mk-install-cmd">(.*?)</code>', html, re.S).group(1)
    assert (
        _command(code) == "splent feature:install splent-io/splent_feature_events --dev"
    )
    assert "Development only" in _section(html, "services")
    assert "store-install__env" in html
    assert "a production build leaves it out" in html


def test_a_production_feature_installs_with_prod(test_client, full_index):
    events = next(f for f in full_index["features"] if f["short"] == "events")
    events["env"] = "prod"
    html = _html(test_client.get("/marketplace/events"))
    code = re.search(r'<code id="mk-install-cmd">(.*?)</code>', html, re.S).group(1)
    assert _command(code).endswith("splent_feature_events --prod")
    assert "Production only" in html


def test_extension_points_offer_what_the_feature_does_not_fill(test_client, full_index):
    points = _section(_html(test_client.get("/marketplace/events")), "extension-points")
    text = _text(points)
    # events fills layout.authenticated_sidebar itself, so it offers only
    # its own slot.
    assert "events.detail.after" in text
    assert "layout.authenticated_sidebar" not in text
    assert "events/list.html" in text
    assert "EventsService" in text
    assert "A refinement can add routes to its blueprint" in text
    assert 'href="/marketplace/talks"' in points


def test_a_refinement_says_what_it_refines_extends_and_overrides(
    test_client, full_index
):
    html = _html(test_client.get("/marketplace/talks"))
    refinement = _section(html, "refinement")
    text = _text(refinement)
    assert 'href="/marketplace/events"' in refinement
    assert "Event with TalkMixin" in text
    assert "events/list.html" in text
    assert "EventsService with TalksService" in text
    assert "Refines events" in html


def test_compatibility_names_the_framework_range_and_packages(test_client, full_index):
    compatibility = _section(
        _html(test_client.get("/marketplace/events")), "compatibility"
    )
    text = _text(compatibility)
    assert ">=3.13" in text
    assert ">=1.9.0" in text
    assert "markdown-it-py[linkify]>=3.0" in text
    assert "splent_framework" not in text


def test_product_lines_say_how_the_feature_is_included(test_client, full_index):
    lines = _section(_html(test_client.get("/marketplace/events")), "product-lines")
    assert "cms_spl" in lines
    assert "Optional" in lines
    installed = "spl_registry.detail" in test_client.application.view_functions
    expected = (
        "/marketplace/spls/cms_spl" if installed else "/marketplace/spls#spl-cms_spl"
    )
    assert f'href="{expected}"' in lines


def test_a_feature_in_an_alternative_group_says_so(test_client, full_index):
    model = full_index["spls"][0]["model"]
    model["features"]["events"].update(
        presence="mandatory", group="calendar", group_kind="alternative"
    )
    model["constraints"] = [["events", "theme"]]
    lines = _section(_html(test_client.get("/marketplace/events")), "product-lines")
    text = _text(lines)
    assert "In a group" in text
    assert "Exactly one of the calendar group" in text
    assert "Needs theme" in text


def test_tags_are_searches_that_wrap(test_client, full_index):
    html = _html(test_client.get("/marketplace/events"))
    assert '<a class="store-tag" href="/marketplace?q=calendar">calendar</a>' in html


# ── a minimal entry from an older index ───────────────────────────────────


def test_an_old_entry_renders_without_the_new_sections(
    test_client, sample_index, monkeypatch
):
    """An entry from before config, commands_help, docker, extensible,
    refinement, dependencies and spls: the sheet renders, and only the
    sections with data appear."""
    import splent_io.splent_feature_marketplace.services as services

    minimal = {
        "id": "acme/splent_feature_legacy",
        "org": "acme",
        "repo": "splent_feature_legacy",
        "short": "legacy",
        "version": "v0.1.0",
        "description": "A feature from an old index",
        "provides": {"commands": ["sync"]},
        "requires": {"env_vars": ["LEGACY_URL", "SPLENT_APP", "WORKING_DIR"]},
    }
    sample_index["features"] = [minimal]
    sample_index["spls"] = []
    monkeypatch.setattr(
        services.MarketplaceService, "_read_local", lambda self: sample_index
    )

    html = _html(test_client.get("/marketplace/legacy"))

    # The bare invocation, without help.
    commands = _section(html, "commands")
    assert (
        _command(
            re.search(r'<code id="mk-cmd-1">(.*?)</code>', commands, re.S).group(1)
        )
        == "splent feature:legacy sync"
    )
    assert "store-cmdlist__help" not in commands
    # Variables it reads, under a title that claims nothing more, and
    # without the framework's own.
    configuration = _section(html, "configuration")
    assert "Settings it reads" in configuration
    assert "LEGACY_URL" in configuration
    assert "SPLENT_APP" not in configuration
    assert "WORKING_DIR" not in configuration
    assert "Required" not in configuration
    for absent in (
        "services",
        "extension-points",
        "refinement",
        "compatibility",
        "product-lines",
    ):
        assert _section(html, absent) is None, absent
    code = re.search(r'<code id="mk-install-cmd">(.*?)</code>', html, re.S).group(1)
    assert _command(code) == "splent feature:install acme/splent_feature_legacy"


def test_a_feature_without_variables_has_no_configuration_section(
    test_client, stub_index
):
    html = _html(test_client.get("/marketplace/theme"))
    assert _section(html, "configuration") is None
    assert _section(html, "commands") is None


def test_the_model_a_feature_publishes_is_drawn(test_client, stub_index):
    events = next(f for f in stub_index["features"] if f["short"] == "events")
    page = _html(test_client.get("/marketplace/events"))
    assert _section(page, "model") is None
    events["uvl"] = (
        "features\n\tevents\n\t\tmandatory\n\t\t\tevents_view {param 'EVENTS_VIEW'}\n"
        "\t\t\t\talternative\n\t\t\t\t\tevents_list {value 'list'}\n"
        "\t\t\t\t\tevents_grid {value 'grid'}\n"
    )
    events["schema"] = {"EVENTS_VIEW": {"type": "enum", "default": "grid"}}
    drawn = _section(_html(test_client.get("/marketplace/events")), "model")
    assert "view EVENTS_VIEW" in _text(drawn)
    assert re.findall(r'is-default"[^>]*>(\w+)<', drawn) == ["grid"]


def test_a_setting_is_described_by_its_schema(test_client, stub_index):
    events = next(f for f in stub_index["features"] if f["short"] == "events")
    events["config"] = [{"key": "EVENTS_VIEW", "default": "grid", "help": ""}]
    events["schema"] = {"EVENTS_VIEW": {"help": "How they are shown."}}
    page = _html(test_client.get("/marketplace/events"))
    assert "How they are shown." in _section(page, "configuration")
