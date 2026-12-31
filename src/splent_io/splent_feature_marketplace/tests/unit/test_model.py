"""The model of a feature, from the index to what its page draws."""

import pytest

from splent_io.splent_feature_marketplace.model import feature_model

UVL = """// What a product chooses.
features
\tproxy {org 'splent-io', package 'splent_feature_proxy'}
\t\tmandatory
\t\t\tproxy_exposure {param 'PROXY_EXPOSURE'}
\t\t\t\talternative
\t\t\t\t\tproxy_edge {value 'edge'}
\t\t\t\t\tproxy_behind {value 'behind'}
\t\t\tInteger proxy_max_mb {param 'PROXY_MAX'}
\t\toptional
\t\t\tproxy_guard_forms {param 'PROXY_GUARD'}
constraints
\tproxy_edge => proxy_guard_forms
"""
SCHEMA = {
    "PROXY_EXPOSURE": {"type": "enum", "default": "edge", "help": "Where it stands."},
    "PROXY_MAX": {"type": "size"},
    "PROXY_GUARD": {"type": "bool", "default": True},
}


def test_each_choice_with_its_values_and_its_default():
    model = feature_model({"uvl": UVL, "schema": SCHEMA})
    exposure, size, guard = model["choices"]
    assert (model["root"], model["rules"]) == (
        "proxy",
        ["proxy_edge => proxy_guard_forms"],
    )
    assert (exposure["name"], exposure["help"]) == ("exposure", "Where it stands.")
    assert [(v["value"], v["default"]) for v in exposure["values"]] == [
        ("edge", True),
        ("behind", False),
    ]
    assert (size["name"], size["kind"], size["values"]) == ("max", "size", [])
    assert (exposure["always"], guard["always"]) == (True, False)
    assert [(v["value"], v["default"]) for v in guard["values"]] == [
        ("on", True),
        ("off", False),
    ]


@pytest.mark.parametrize(
    ("default", "shown"),
    [(20 * 1024**2, "20 MB"), (1536, "1536 B"), (0, "0"), ("2G", "2G")],
)
def test_the_size_it_has_by_default(default, shown):
    schema = {"PROXY_MAX": {"type": "size", "default": default}}
    size = feature_model({"uvl": UVL, "schema": schema})["choices"][1]
    assert size["values"] == [{"value": shown, "default": True}]


def test_without_the_schema_nothing_is_said_to_be_the_default():
    choices = feature_model({"uvl": UVL})["choices"]
    assert not any(value["default"] for c in choices for value in c["values"])


@pytest.mark.parametrize(
    "uvl",
    [
        None,
        7,
        "",
        "features\n\tproxy\n",
        "features\n\tmandatory\n\t\tproxy\n",
        "features\n\ta\n\tb\n",
        "features\n\ta\n\t\t<script>\n",
    ],
)
def test_what_is_not_a_model_draws_nothing(uvl):
    assert feature_model({"uvl": uvl}) is None
