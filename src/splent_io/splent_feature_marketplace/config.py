"""marketplace feature configuration.

[tool.splent.config_schema] in pyproject.toml declares the index this
marketplace browses (SPLENT_INDEX_URL), how long a fetched one is reused
(SPLENT_INDEX_TTL_SECONDS) and the forge the features live on
(SPLENT_FORGE_HOST, the same variable as the CLI's). The framework resolves
each one into app.config, typed, right after inject_config: the default, the
product's [tool.splent.config], then the environment.
"""


def inject_config(app):
    """Nothing to derive: the framework resolves every declared key."""
