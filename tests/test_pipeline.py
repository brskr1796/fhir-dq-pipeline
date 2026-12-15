import json

import pytest

from fhirdq.checks import CHECKS
from fhirdq.generate import DEFECTS, generate
from fhirdq.pipeline import run


@pytest.fixture(scope="module")
def dirty(tmp_path_factory):
    d = tmp_path_factory.mktemp("dirty")
    manifest = generate(d, seed=42, seed_defects=True)
    return manifest, {r["check"]: r for r in run(d)}


@pytest.fixture(scope="module")
def clean(tmp_path_factory):
    d = tmp_path_factory.mktemp("clean")
    generate(d, seed=7, seed_defects=False)
    return run(d)


def test_every_check_has_a_seeded_defect():
    assert {c.name for c in CHECKS} == set(DEFECTS)


@pytest.mark.parametrize("name", sorted(DEFECTS))
def test_seeded_defects_are_caught_exactly(dirty, name):
    manifest, results = dirty
    assert results[name]["failed"] == manifest[name], name
    assert not results[name]["passed"]


def test_clean_data_raises_no_failures(clean):
    failing = [r["check"] for r in clean if r["failed"]]
    assert failing == [], f"false positives: {failing}"


def test_generation_is_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    generate(a, seed=1)
    generate(b, seed=1)
    for f in ("patient", "condition", "encounter"):
        assert (a / f"{f}.ndjson").read_text() == (b / f"{f}.ndjson").read_text()


def test_manifest_written(tmp_path):
    generate(tmp_path)
    assert json.loads((tmp_path / "manifest.json").read_text()) == DEFECTS
