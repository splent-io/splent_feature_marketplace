"""The compiled catalog says what the written one says.

A page reads messages.mo. A text added to messages.po and not compiled is
translated in the repository and still in English on the site.
"""

import gettext
import io
from pathlib import Path

import pytest
from babel.messages import mofile, pofile

CATALOGS = sorted((Path(__file__).parents[2] / "translations").glob("*/*/*.po"))


def _texts(stream):
    catalog = gettext.GNUTranslations(stream)._catalog
    return {key: text for key, text in catalog.items() if key}


def test_there_are_catalogs():
    assert CATALOGS


@pytest.mark.parametrize("written", CATALOGS, ids=lambda p: p.parts[-3])
def test_the_compiled_catalog_is_up_to_date(written):
    fresh = io.BytesIO()
    with written.open("rb") as po:
        mofile.write_mo(fresh, pofile.read_po(po))
    fresh.seek(0)
    with written.with_suffix(".mo").open("rb") as mo:
        assert _texts(mo) == _texts(fresh), "run pybabel compile"
