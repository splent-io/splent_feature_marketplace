"""marketplace feature configuration.

Exposes the SPLENT index location so products can point the catalog at a
different index (e.g. a private org index) via their .env.

To regenerate from source code: splent feature:inject-config splent_feature_marketplace
"""

import os

from splent_io.splent_feature_marketplace.services import (
    CACHE_TTL_SECONDS,
    DEFAULT_FORGE_HOST,
    DEFAULT_INDEX_URL,
)


def inject_config(app):
    # setdefault: respect anything the product/.env already set; only fill gaps.
    app.config.setdefault(
        "SPLENT_INDEX_URL", os.getenv("SPLENT_INDEX_URL", DEFAULT_INDEX_URL)
    )
    # The forge the features live on. It names the Source of a feature
    # sheet, builds repository links the index carries none of, and tells the
    # publishing page where developers release. Same variable as the CLI's.
    app.config.setdefault(
        "SPLENT_FORGE_HOST", os.getenv("SPLENT_FORGE_HOST") or DEFAULT_FORGE_HOST
    )
    # How long a fetched index is reused before it is read again. Low so a
    # publication shows up here on its own; raise it if the index is large
    # or served from somewhere slow.
    app.config.setdefault(
        "SPLENT_INDEX_TTL_SECONDS",
        int(os.getenv("SPLENT_INDEX_TTL_SECONDS", CACHE_TTL_SECONDS)),
    )
