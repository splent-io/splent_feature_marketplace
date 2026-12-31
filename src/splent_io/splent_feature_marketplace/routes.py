import os
from urllib.parse import urlparse

from flask import (
    abort,
    current_app,
    has_app_context,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_babel import gettext as _

from splent_io.splent_feature_marketplace import marketplace_bp
from splent_io.splent_feature_marketplace.services import (
    DEFAULT_FORGE_HOST,
    feature_location,
    feature_origin,
    feature_repository,
    install_command,
    install_flag,
    line_releases,
    line_rules,
    product_features,
    product_line,
    product_readme,
    product_release,
    product_repository,
)
from splent_framework.services.service_locator import service_proxy

marketplace_service = service_proxy("MarketplaceService")


def forge_host() -> str:
    """The forge this product's features live on.

    The product's config wins, then the environment the CLI reads
    (SPLENT_FORGE_HOST), then the CLI's own default.
    """
    if has_app_context():
        configured = current_app.config.get("SPLENT_FORGE_HOST")
        if configured:
            return str(configured)
    return os.getenv("SPLENT_FORGE_HOST") or DEFAULT_FORGE_HOST


def source_label(feature: dict, repo_url: str) -> str | None:
    """What the Source row of a feature sheet says: the host the code is on.

    The index records it as ``host``. Entries without it (older indexes,
    which said "github" for any released tag) fall back to the host of the
    repository link beside it.
    """
    source = feature.get("source")
    if not source:
        return None
    if source == "workspace":
        return _("Local workspace")
    return feature_origin(feature) or urlparse(repo_url or "").netloc or None


def spl_detail_url(name: str) -> str | None:
    """The page of one product line, when the product installs the registry.

    SOFT dependency on spl_registry, like the configurator link below: the
    endpoint is looked up at runtime and never imported.
    """
    if "spl_registry.detail" not in current_app.view_functions:
        return None
    return url_for("spl_registry.detail", name=name)


def spl_anchor(name: str) -> str:
    """The id of a line's row on the product lines page."""
    return f"spl-{name}"


def spl_link(name: str) -> str:
    """Where a product line's name leads: its own page when the registry is
    installed, otherwise its row on the product lines page."""
    return spl_detail_url(name) or (
        url_for("marketplace.spls") + "#" + spl_anchor(name)
    )


SIGNUP_ENDPOINT = "signup.show_signup_form"
LOGIN_ENDPOINT = "auth.login"


def account_url() -> str | None:
    """Where a developer gets the account a product line is published with.

    SOFT dependency on signup and auth: the sign-up page when the product
    installs it, the log in page otherwise, nothing without either.
    """
    for endpoint in (SIGNUP_ENDPOINT, LOGIN_ENDPOINT):
        if endpoint in current_app.view_functions:
            return url_for(endpoint)
    return None


@marketplace_bp.route("/features", methods=["GET"])
def index():
    """Public catalog: feature grid with free-text search and filters."""
    query = (request.args.get("q") or "").strip()
    archetype = (request.args.get("archetype") or "").strip() or None
    category = (request.args.get("category") or "").strip() or None

    features = marketplace_service.search(
        query=query or None, category=category, archetype=archetype
    )
    return render_template(
        "marketplace/index.html",
        features=features,
        query=query,
        archetype=archetype,
        category=category,
        archetypes=marketplace_service.archetypes(),
        categories=marketplace_service.categories(),
        total_features=len(marketplace_service.all_features()),
        total_spls=len(marketplace_service.spls()),
        total_products=len(marketplace_service.products()),
        origin_of=feature_origin,
        link_of=marketplace_service.link_key,
    )


@marketplace_bp.route("/spls", methods=["GET"])
def spls():
    """The SPLs of the index, with their mandatory/optional/alternative features."""
    # An SPL model may reference features that are not published in the index
    # (e.g. only on a forge or PyPI): those render as unlinked "external" chips
    # instead of pointing to a detail page that would 404.
    known_shorts = {
        feature.get("short") for feature in marketplace_service.all_features()
    }
    # SOFT dependency on the configurator feature: the "Configure this line"
    # CTA only renders when the product actually installs it. The URL is
    # built here (not in the template) so the reference stays behind the
    # runtime guard.
    has_configurator = "configurator.configure" in current_app.view_functions
    spl_views = []
    for spl in marketplace_service.spls():
        model_features = (spl.get("model") or {}).get("features") or {}
        mandatory, optional, groups = [], [], {}
        for short, meta in model_features.items():
            entry = dict(
                meta if isinstance(meta, dict) else {},
                short=short,
                external=short not in known_shorts,
            )
            group = entry.get("group")
            if group:
                bucket = groups.setdefault(
                    group,
                    {"kind": entry.get("group_kind"), "options": [], "required": False},
                )
                bucket["options"].append(entry)
                # A group under the mandatory branch must be filled; one under
                # the optional branch (the captcha group of cms_spl) may stay
                # empty, so "choose exactly one" would be wrong there.
                if entry.get("presence") == "mandatory":
                    bucket["required"] = True
            elif entry.get("presence") == "mandatory":
                mandatory.append(entry)
            else:
                optional.append(entry)
        spl_views.append(
            {
                "name": spl.get("name"),
                "anchor": spl_anchor(spl.get("name")),
                "description": spl.get("description"),
                "uvl": spl.get("uvl") or {},
                "rules": line_rules(spl.get("model")),
                "mandatory": sorted(mandatory, key=lambda e: e["short"]),
                "optional": sorted(optional, key=lambda e: e["short"]),
                "groups": groups,
                "configure_url": (
                    url_for("configurator.configure", spl_name=spl.get("name"))
                    if has_configurator
                    else None
                ),
                "detail_url": spl_detail_url(spl.get("name")),
                "release": next((r["version"] for r in line_releases(spl)), None),
                "products": marketplace_service.products_of_line(spl.get("name")),
            }
        )
    return render_template("marketplace/spls.html", spls=spl_views)


@marketplace_bp.route("/spls/<name>/releases", methods=["GET"])
def releases(name):
    """The releases of a line: what each has, what it changed, who is on it."""
    if name not in {spl.get("name") for spl in marketplace_service.spls()}:
        abort(404)
    return render_template(
        "marketplace/releases.html",
        name=name,
        releases=marketplace_service.releases_of_line(name),
        behind=[
            p["name"]
            for p in marketplace_service.products_of_line(name)
            if not product_release(p)
        ],
        known_shorts=marketplace_service.known_shorts(),
    )


def product_view(product: dict) -> dict:
    """What a card and a page say of one product."""
    line = product_line(product)
    known = {spl.get("name") for spl in marketplace_service.spls()}
    return {
        "name": product["name"],
        "description": product.get("description"),
        "version": str(product.get("version") or "").lstrip("v"),
        "line": line,
        # A line that is not published here has no page to lead to.
        "line_url": spl_link(line) if line in known else None,
        "release": product_release(product),
        "newest": next(
            (r["version"] for r in marketplace_service.releases_of_line(line)), None
        ),
        "features": product_features(product),
    }


@marketplace_bp.route("/products", methods=["GET"])
def products():
    """The products built with SPLENT, by the line each comes from."""
    line = (request.args.get("line") or "").strip() or None
    views = [product_view(p) for p in marketplace_service.products()]
    return render_template(
        "marketplace/products.html",
        products=[v for v in views if line is None or v["line"] == line],
        lines=sorted({v["line"] for v in views if v["line"]}),
        line=line,
    )


@marketplace_bp.route("/products/<name>", methods=["GET"])
def product(name):
    """One product: its README, its line and its features."""
    entry = marketplace_service.find_product(name)
    if entry is None:
        abort(404)
    spl = entry.get("spl") if isinstance(entry.get("spl"), dict) else {}
    return render_template(
        "marketplace/product.html",
        product=product_view(entry),
        readme=product_readme(entry),
        repo_url=product_repository(entry),
        doi=spl.get("doi"),
        siblings=[
            p["name"]
            for p in marketplace_service.products_of_line(product_line(entry))
            if p["name"] != name
        ],
        known_shorts=marketplace_service.known_shorts(),
    )


@marketplace_bp.route("/publish", methods=["GET"])
def publish():
    """How third parties publish: sign in once, then release. The release
    lists the feature here and the next index build reads it."""
    return render_template(
        "marketplace/publish.html",
        account_url=account_url(),
        account_is_signup=SIGNUP_ENDPOINT in current_app.view_functions,
    )


def repo_url_for(feature: dict) -> str:
    """The repository link of a feature sheet."""
    url = feature_repository(feature).get("url")
    if url:
        return url
    # No URL in the index (a --local build): build one from the host the
    # entry names, else the configured forge (see forge_host).
    host = feature.get("host") or forge_host()
    return f"https://{host}/{feature.get('org')}/{feature.get('repo')}"


@marketplace_bp.route("/features/<path:short>", methods=["GET"])
def detail(short):
    """Full feature sheet: contract, dependencies, install command."""
    feature = marketplace_service.find(short)
    if feature is None:
        abort(404)

    repo_url = repo_url_for(feature)

    # Distribution is two independent axes. A feature is in this catalog
    # because it has a released git tag, which says nothing about PyPI: the
    # indexer records PyPI separately as {published, latest, has_current}.
    # Testing the dict for truth reported every feature as published, since a
    # dict saying "published": false is still a non-empty dict.
    pypi = feature.get("pypi")
    if isinstance(pypi, dict):
        on_pypi = bool(pypi.get("published"))
        pypi_version = pypi.get("latest")
        pypi_has_current = bool(pypi.get("has_current"))
    elif isinstance(pypi, str) and pypi:
        on_pypi, pypi_version, pypi_has_current = True, pypi, True
    else:
        on_pypi, pypi_version, pypi_has_current = False, None, False

    sheet = marketplace_service.sheet(feature)
    for line in sheet["lines"]:
        line["url"] = spl_link(line["name"])

    return render_template(
        "marketplace/detail.html",
        feature=feature,
        sheet=sheet,
        repo_url=repo_url,
        location=feature_location(feature),
        source_label=source_label(feature, repo_url),
        pypi_version=pypi_version,
        pypi_has_current=pypi_has_current,
        on_pypi=on_pypi,
        # A feature limited to one environment installs with its flag, so
        # the command says where it lands (features_dev or features_prod).
        install_command=install_command(feature),
        install_env=install_flag(feature).lstrip("-"),
        # A feature named here but absent from the index is drawn as an
        # unlinked chip instead of a link to a 404.
        known_shorts=marketplace_service.known_shorts(),
        collisions=marketplace_service.collisions_for(feature.get("short")),
        products=marketplace_service.products_using(feature),
    )


# What had a section of its own under /marketplace. The rest were features.
MOVED = ("spls", "products", "publish")


@marketplace_bp.route("/marketplace", methods=["GET"])
@marketplace_bp.route("/marketplace/<path:page>", methods=["GET"])
def moved(page=""):
    """The addresses from when every page was under /marketplace."""
    if page.split("/")[0] in MOVED:
        address = f"/{page}"
    else:
        address = url_for("marketplace.detail", short=page) if page else "/features"
    query = request.query_string.decode()
    return redirect(address + (f"?{query}" if query else ""), code=301)


@marketplace_bp.route("/")
def home():
    """The catalog is this product's landing page."""
    return redirect(url_for("marketplace.index"))
