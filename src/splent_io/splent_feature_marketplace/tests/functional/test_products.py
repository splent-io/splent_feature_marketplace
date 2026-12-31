"""The products: a list, a page with how to start each, and their product line."""

import copy
import html as html_lib
import re

import pytest

README = """# campus_site

## Try it on your computer

```bash
splent product:select campus_site
splent product:derive --dev
```

See [the settings](deploy/README.md) and [the docs](https://docs.splent.io).

<script>alert(1)</script>
"""


@pytest.fixture()
def products(stub_index):
    stub_index["products"] = [
        {
            "name": "campus_site",
            "version": "v0.2.0",
            "description": "The site of a campus",
            "spl": {"name": "cms_spl", "doi": "10.1234/v2", "version": "2"},
            "features": [
                {
                    "short": "auth",
                    "package": "splent_feature_auth",
                    "version": "v1.0.0",
                },
                {
                    "short": "events",
                    "package": "splent_feature_events",
                    "version": "v1.1.0",
                },
            ],
            "readme": README,
            "repository": {"url": "https://git.splent.io/splent-io/campus_site"},
        },
        {"name": "bare_app", "version": "v0.1.0", "spl": None, "features": []},
    ]
    return stub_index["products"]


def _text(response):
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    return html_lib.unescape(re.sub(r"<[^>]+>", "", page))


def test_the_list_shows_each_product_and_its_line(test_client, products):
    page = test_client.get("/products").get_data(as_text=True)
    assert 'href="/products/campus_site"' in page
    assert 'href="/products/bare_app"' in page
    assert "cms_spl" in page


def test_the_list_can_be_limited_to_a_line(test_client, products):
    page = test_client.get("/products?line=cms_spl").get_data(as_text=True)
    assert "campus_site" in page
    assert "bare_app" not in page


def test_the_page_is_the_readme_of_the_repository(test_client, products):
    page = test_client.get("/products/campus_site").get_data(as_text=True)
    text = _text(test_client.get("/products/campus_site"))
    assert "Try it on your computer" in text
    assert "splent product:select campus_site" in text
    # The title is the page's own, so it is not said twice.
    assert page.count(">campus_site</h1>") == 1
    # A link inside the repository leads there, and one outside is untouched.
    base = "https://git.splent.io/splent-io/campus_site"
    assert f'href="{base}/src/HEAD/deploy/README.md"' in page
    assert 'href="https://docs.splent.io"' in page


def test_a_link_of_a_repository_on_github_leads_to_its_file(test_client, products):
    products[0]["repository"]["url"] = "https://github.com/acme/campus_site"
    page = test_client.get("/products/campus_site").get_data(as_text=True)
    assert (
        'href="https://github.com/acme/campus_site/blob/HEAD/deploy/README.md"' in page
    )


def test_the_readme_cannot_run_a_script(test_client, products):
    page = test_client.get("/products/campus_site").get_data(as_text=True)
    assert "alert(1)</script>" not in page


def test_the_line_and_its_products_lead_to_each_other(test_client, products):
    product = test_client.get("/products/campus_site")
    assert "spls" in re.search(
        r'<a href="([^"]+)">cms_spl</a>', product.get_data(as_text=True)
    ).group(1)
    lines = test_client.get("/spls").get_data(as_text=True)
    assert 'href="/products/campus_site"' in lines


def test_a_feature_names_the_products_that_use_it(test_client, products):
    page = test_client.get("/features/events").get_data(as_text=True)
    assert 'href="/products/campus_site"' in page
    page = test_client.get("/features/mail").get_data(as_text=True)
    assert "/products/campus_site" not in page


def test_a_product_with_nothing_declared_still_has_a_page(test_client, products):
    page = _text(test_client.get("/products/bare_app"))
    assert "bare_app" in page
    assert "campus_site" not in page


def test_an_unknown_product_is_not_found(test_client, products):
    assert test_client.get("/products/nope").status_code == 404


def test_an_index_without_products_shows_an_empty_list(test_client, stub_index):
    assert "No products here yet." in _text(test_client.get("/products"))


def test_a_product_with_an_impossible_name_is_left_out(test_client, products):
    products[0]["name"] = "../x"
    assert "../x" not in _text(test_client.get("/products"))


def test_the_products_are_under_the_version_of_the_feature_they_have(
    test_client, products
):
    other = copy.deepcopy(products[0])
    other["name"] = "ahead_site"
    other["features"][1]["version"] = "v1.10.0"
    products.append(other)

    page = _text(test_client.get("/features/events"))

    newest, older = page.index("With events 1.10.0"), page.index("With events 1.1.0")
    assert newest < page.index("ahead_site") < older < page.index("campus_site")
