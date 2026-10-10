"""How the feature sheet reads an index entry.

The index is remote JSON written by several CLI versions. Every reader takes
the shape a current entry has and answers "nothing" for a missing key, a
null or a value of the wrong type, so the page loses a section instead of
failing.
"""

import pytest

from splent_io.splent_feature_marketplace import services
from splent_io.splent_feature_marketplace.services import (
    MarketplaceService,
    compatibility,
    extension_points,
    feature_commands,
    feature_dependencies,
    feature_docker,
    feature_settings,
    install_command,
    line_rules,
    parse_port,
    refinement_of,
    split_requirement,
)


# ── commands ──────────────────────────────────────────────────────────────


def test_a_command_with_help_is_its_full_invocation():
    feature = {
        "short": "auth",
        "provides": {
            "commands": ["set-role"],
            "commands_help": {
                "set-role": {"usage": "EMAIL ROLE", "help": "Change a user's role."}
            },
        },
    }
    assert feature_commands(feature) == [
        {
            "name": "set-role",
            "invocation": "splent feature:auth set-role EMAIL ROLE",
            "help": "Change a user's role.",
        }
    ]


def test_a_command_without_help_is_the_bare_invocation():
    feature = {"short": "auth", "provides": {"commands": ["list-users"]}}
    assert feature_commands(feature) == [
        {
            "name": "list-users",
            "invocation": "splent feature:auth list-users",
            "help": "",
        }
    ]


@pytest.mark.parametrize("provides", [None, {}, {"commands": None}, {"commands": "x"}])
def test_no_commands_in_any_shape_is_an_empty_list(provides):
    assert feature_commands({"short": "auth", "provides": provides}) == []


# ── configuration ─────────────────────────────────────────────────────────


def test_declared_settings_keep_default_requirement_and_help():
    feature = {
        "config": [
            {"key": "A", "default": "1", "required": False, "help": "The a."},
            {"key": "B", "default": "", "required": True, "help": ""},
            "junk",
            {"default": "no key"},
        ]
    }
    assert feature_settings(feature) == {
        "declared": True,
        "per_product": False,
        "settings": [
            {
                "key": "A",
                "default": "1",
                "per_product": False,
                "required": False,
                "help": "The a.",
            },
            {
                "key": "B",
                "default": "",
                "per_product": False,
                "required": True,
                "help": "",
            },
        ],
    }


def test_a_product_placeholder_reads_as_product():
    """__PRODUCT__ is an internal marker; the sheet says <product>."""
    feature = {"config": [{"key": "WEB", "default": "__PRODUCT___web"}]}
    sheet = feature_settings(feature)
    assert sheet["settings"][0]["default"] == "<product>_web"
    assert sheet["per_product"] is True


def test_without_config_the_variables_it_reads_stand_in_without_the_frameworks():
    feature = {
        "requires": {
            "env_vars": [
                "MAIL_HOST",
                "SPLENT_APP",
                "WORKING_DIR",
                "MARIADB_HOSTNAME",
                "FLASK_ENV",
            ]
        }
    }
    settings = feature_settings(feature)
    assert settings["declared"] is False
    assert [s["key"] for s in settings["settings"]] == ["MAIL_HOST"]
    assert settings["settings"][0]["required"] is False


def test_an_empty_config_falls_back_to_the_variables():
    feature = {"config": [], "requires": {"env_vars": ["MAIL_HOST"]}}
    assert feature_settings(feature)["declared"] is False


# ── docker ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "mapping,expected",
    [
        (
            "${ES_HOST_PORT}:9200",
            {"container": "9200", "host": "", "host_var": "ES_HOST_PORT"},
        ),
        ("8080:80", {"container": "80", "host": "8080", "host_var": ""}),
        ("127.0.0.1:8080:80", {"container": "80", "host": "8080", "host_var": ""}),
        ("9100", {"container": "9100", "host": "", "host_var": ""}),
        (
            "${PMA_HOST_PORT:-8081}:80",
            {"container": "80", "host": "", "host_var": "PMA_HOST_PORT"},
        ),
    ],
)
def test_a_port_mapping_reads_as_container_and_host(mapping, expected):
    port = parse_port(mapping)
    assert {k: port[k] for k in expected} == expected
    assert port["raw"] == mapping


def test_docker_is_none_without_services_or_ports():
    assert feature_docker({"docker": None}) is None
    assert feature_docker({}) is None
    assert feature_docker({"docker": {"services": [], "ports": []}}) is None


def test_docker_reads_every_part():
    docker = feature_docker(
        {
            "docker": {
                "services": ["s"],
                "ports": ["1:2"],
                "volumes": ["v"],
                "build": True,
                "healthcheck": False,
                "depends_on": {"services": ["db"]},
            },
            "provides": {"docker": ["docker-compose.yml"]},
        }
    )
    assert docker["services"] == ["s"]
    assert docker["volumes"] == ["v"]
    assert docker["build"] is True
    assert docker["healthcheck"] is False
    assert docker["depends_on"] == ["db"]
    assert docker["compose_files"] == ["docker-compose.yml"]


# ── extension points and refinement ───────────────────────────────────────


def test_the_hooks_a_feature_fills_are_not_offered():
    points = extension_points(
        {
            "provides": {"hooks": ["layout.sidebar"]},
            "extensible": {"hooks": ["layout.sidebar", "x.after"], "routes": False},
        }
    )
    assert points["hooks"] == ["x.after"]


def test_nothing_extensible_is_none():
    assert extension_points({"extensible": None}) is None
    assert (
        extension_points(
            {
                "provides": {"hooks": ["layout.sidebar"]},
                "extensible": {"hooks": ["layout.sidebar"], "routes": False},
            }
        )
        is None
    )


def test_a_refinement_names_its_base_and_its_changes():
    refinement = refinement_of(
        {
            "refinement": {
                "refines": "splent_feature_projects",
                "extends": {
                    "models": [{"target": "Project", "mixin": "ResearchMixin"}],
                    "routes": [{"blueprint": "projects", "module": "routes_extra"}],
                },
                "overrides": {
                    "templates": [{"target": "projects/list.html"}],
                    "services": [{"target": "S", "replacement": "T"}],
                    "hooks": "not a list",
                },
            }
        }
    )
    assert refinement["base"] == "projects"
    assert refinement["models"] == [{"target": "Project", "mixin": "ResearchMixin"}]
    assert refinement["routes"] == [{"blueprint": "projects", "module": "routes_extra"}]
    assert refinement["templates"] == [
        {"target": "projects/list.html", "replacement": ""}
    ]
    assert refinement["services"] == [{"target": "S", "replacement": "T"}]
    assert refinement["hooks"] == []


@pytest.mark.parametrize("value", [None, {}, {"refines": ""}, "x"])
def test_no_refinement_is_none(value):
    assert refinement_of({"refinement": value}) is None


# ── compatibility ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "requirement,expected",
    [
        ("splent_framework>=1.8.0", ("splent_framework", ">=1.8.0")),
        ("markdown-it-py[linkify]>=3.0", ("markdown-it-py", ">=3.0")),
        ("elasticsearch>=8,<9", ("elasticsearch", ">=8,<9")),
        ("email_validator", ("email_validator", "")),
        ('pytz>=2024.1; python_version>"3"', ("pytz", ">=2024.1")),
    ],
)
def test_a_requirement_splits_into_name_and_range(requirement, expected):
    assert split_requirement(requirement) == expected


def test_compatibility_separates_the_framework_from_the_packages():
    compat = compatibility(
        {
            "requires_python": ">=3.13",
            "dependencies": ["splent-framework>=1.9.0", "nh3>=0.2"],
        }
    )
    assert compat["python"] == ">=3.13"
    assert compat["framework"] == ">=1.9.0"
    assert [p["raw"] for p in compat["packages"]] == ["nh3>=0.2"]


def test_an_unpinned_framework_is_any_version():
    assert compatibility({"dependencies": ["splent_framework"]})["framework"] == "*"


def test_nothing_known_is_none():
    assert compatibility({}) is None
    assert compatibility({"dependencies": None, "requires_python": None}) is None


# ── dependencies and install ──────────────────────────────────────────────


def test_manual_requirements_join_the_hard_ones_once():
    deps = feature_dependencies(
        {
            "requires": {
                "features": ["auth"],
                "features_manual": ["auth", "media"],
                "features_optional": ["media", "mail"],
            },
            "used_by": ["x"],
        }
    )
    assert deps["requires"] == ["auth", "media"]
    assert deps["optional"] == ["mail"]
    assert deps["used_by"] == ["x"]


@pytest.mark.parametrize(
    "env,flag", [("dev", " --dev"), ("prod", " --prod"), (None, ""), ("both", "")]
)
def test_the_install_command_carries_the_environment_flag(env, flag):
    feature = {"id": "splent-io/splent_feature_mailhog", "env": env}
    assert install_command(feature) == (
        "splent feature:install splent-io/splent_feature_mailhog" + flag
    )


# ── product lines ─────────────────────────────────────────────────────────


def _service_with(monkeypatch, spls, features=()):
    index = {"features": list(features), "spls": spls, "collisions": []}
    monkeypatch.setattr(MarketplaceService, "_load_index", lambda self: index)
    return MarketplaceService()


def test_lines_including_a_feature_name_its_role(monkeypatch):
    model = {
        "features": {
            "auth": {"presence": "mandatory"},
            "redis": {"presence": "optional"},
            "session_redis": {
                "presence": "mandatory",
                "group": "session",
                "group_kind": "alternative",
            },
            "recaptcha": {
                "presence": "optional",
                "group": "captcha",
                "group_kind": "or",
            },
        },
        "constraints": [["session_redis", "redis"], ["auth", "settings"]],
    }
    service = _service_with(
        monkeypatch,
        [{"name": "b_spl", "model": model}, {"name": "a_spl", "model": None}],
    )

    def role(short):
        lines = service.lines_including({"short": short})
        return [(line["name"], line["role"], line["group"]) for line in lines]

    assert role("auth") == [("b_spl", "mandatory", None)]
    assert role("redis") == [("b_spl", "optional", None)]
    assert role("session_redis") == [("b_spl", "alternative", "session")]
    assert role("recaptcha") == [("b_spl", "or", "captcha")]
    assert role("nothing") == []
    line = service.lines_including({"short": "session_redis"})[0]
    assert line["group_required"] is True
    assert line["needs"] == ["redis"]


def test_a_line_matches_the_package_when_the_name_differs(monkeypatch):
    model = {"features": {"Sessions": {"package": "splent_feature_sessions"}}}
    service = _service_with(monkeypatch, [{"name": "x", "model": model}])
    lines = service.lines_including(
        {"short": "sessions", "repo": "splent_feature_sessions"}
    )
    assert [line["name"] for line in lines] == ["x"]


def test_refined_by_lists_the_features_refining_this_one(monkeypatch):
    service = _service_with(
        monkeypatch,
        [],
        features=[
            {"short": "projects"},
            {"short": "research", "refinement": {"refines": "splent_feature_projects"}},
        ],
    )
    assert service.refined_by({"short": "projects"}) == ["research"]
    assert service.refined_by({"short": "research"}) == []


def test_line_rules_read_the_constraints():
    assert line_rules({"constraints": [["a", "b"], ["bad"], "x"]}) == [
        {"feature": "a", "needs": "b"}
    ]
    assert line_rules(None) == []


def test_the_framework_variables_are_not_the_features():
    assert services.is_framework_env_var("SPLENT_APP")
    assert services.is_framework_env_var("MARIADB_PASSWORD")
    assert not services.is_framework_env_var("MAIL_HOST")
