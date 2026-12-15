from pathlib import Path

import pytest

from fueltrip_pipelines.common import PumpRecord
from fueltrip_pipelines.load.vehicles import validate_dir, validate_mileage_row
from fueltrip_pipelines.transform import (
    ValidationReport,
    dedupe,
    haversine_m,
    load_brand_aliases,
    normalise_brand,
    validate,
)

ALIASES = load_brand_aliases()


@pytest.mark.parametrize("raw,code", [
    ("Indian Oil", "indian_oil"), ("IOCL", "indian_oil"), ("IndianOil petrol pump", "indian_oil"),
    ("Hp petrol bunk", "hindustan_petroleum"), ("HPCL", "hindustan_petroleum"),
    ("Bharat Petroleum", "bharat_petroleum"), ("Nayara Energy", "nayara"), ("Essar", "nayara"),
    ("Jio-bp", "jio_bp"), ("Shell", "shell"), ("Petrol Pump", None), (None, None), ("Raju Filling Station", None),
])
def test_brand_normalisation(raw, code):
    assert normalise_brand(raw, ALIASES) == code


def test_validate_rejects_outside_india_and_bad_coordinates():
    rep = ValidationReport()
    recs = [PumpRecord("a", 17.4, 78.5), PumpRecord("b", 51.5, -0.1), PumpRecord("c", float("nan"), 78.0),
            PumpRecord("d", 17.0, 78.0, name="  Two   Spaces  ")]
    out = list(validate(recs, rep))
    assert [r.source_record_id for r in out] == ["a", "d"]
    assert out[1].name == "Two Spaces"
    assert rep.rejected_outside_india == 1 and rep.rejected_bad_coordinates == 1


def test_missing_names_stay_missing():
    rep = ValidationReport()
    out = list(validate([PumpRecord("a", 17.4, 78.5, name=None)], rep))
    assert out[0].name is None


def test_dedupe_merges_close_compatible_listings_only():
    a = PumpRecord("a", 17.40000, 78.50000, brand_code="indian_oil")
    b = PumpRecord("b", 17.40020, 78.50000, brand_code="indian_oil")   # ~22 m: duplicate
    c = PumpRecord("c", 17.40030, 78.50000, brand_code="shell")        # close but different brand: kept
    d = PumpRecord("d", 17.41000, 78.50000)                            # ~1.1 km: kept
    kept, dups = dedupe([a, b, c, d])
    assert [k.source_record_id for k in kept] == ["a", "c", "d"]
    assert dups[0][0].source_record_id == "b" and dups[0][2] < 80


def test_haversine():
    assert haversine_m(17.0, 78.0, 18.0, 78.0) == pytest.approx(111_195, rel=0.01)


def test_mileage_row_without_provenance_rejected():
    errs = validate_mileage_row(2, {"brand_slug": "x", "model_slug": "y", "variant_slug": "z", "kmpl": "40",
                                    "category": "official_claimed", "source_url": "", "source_organization": "",
                                    "source_type": ""})
    assert any("source_url" in e for e in errs) and any("source_organization" in e for e in errs)


def test_approved_mileage_needs_reviewer():
    row = {"brand_slug": "x", "model_slug": "y", "variant_slug": "z", "kmpl": "40", "category": "official_claimed",
           "source_url": "https://example.org/spec", "source_organization": "Maker", "source_type": "manufacturer_spec",
           "review_status": "approved"}
    assert any("reviewer" in e for e in validate_mileage_row(2, row))


def test_fixture_rows_rejected_from_production_catalogue():
    row = {"brand_slug": "x", "model_slug": "y", "variant_slug": "z", "kmpl": "40", "category": "official_claimed",
           "source_url": "https://example.org/spec", "source_organization": "Maker", "source_type": "manufacturer_spec",
           "is_test_fixture": "true"}
    assert any("fixtures" in e for e in validate_mileage_row(2, row))


def test_production_catalogue_is_valid():
    repo = Path(__file__).resolve().parents[2]
    assert validate_dir(repo / "data" / "vehicles") == []
