"""
Test Suite — Logistics Data Pipeline
--------------------------------------
Tests cover:
  - Validator: valid records, invalid records, field normalization
  - Transformer: field mapping, derived fields, summary stats, JSON output
  - Pipeline: end-to-end integration with fixture data (no live API calls)
"""

import json
import os
import pytest
import tempfile

from src.parsers.validator import ShipmentRecord, validate_records
from src.transformers.transform import transform_record, build_summary_stats, to_dashboard_json


# ── Fixtures ──────────────────────────────────────────────────────────────────

FIXTURE_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "sample_shipments.json")

@pytest.fixture
def raw_records():
    with open(FIXTURE_PATH) as f:
        return json.load(f)

@pytest.fixture
def valid_record_dict():
    return {
        "id": "test-001",
        "name": "Test Warehouse",
        "brewery_type": "regional",
        "address_1": "123 Main St",
        "city": "Denver",
        "state_province": "CO",
        "postal_code": "80201",
        "country": "US",
        "longitude": "-104.9903",
        "latitude": "39.7392",
        "phone": "3035550100",
        "website_url": "https://tracking.example.com/test-001",
    }

@pytest.fixture
def valid_shipment(valid_record_dict):
    return ShipmentRecord(**valid_record_dict)


# ── Validator Tests ────────────────────────────────────────────────────────────

class TestValidator:

    def test_valid_record_passes(self, valid_record_dict):
        record = ShipmentRecord(**valid_record_dict)
        assert record.id == "test-001"
        assert record.name == "Test Warehouse"

    def test_name_is_stripped(self):
        record = ShipmentRecord(id="abc", name="  Padded Name  ")
        assert record.name == "Padded Name"

    def test_empty_name_raises(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            ShipmentRecord(id="abc", name="")

    def test_empty_id_raises(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            ShipmentRecord(id="", name="Valid Name")

    def test_shipment_type_normalization(self):
        """brewery_type values should map to logistics shipment type codes."""
        cases = {
            "micro":     "express",
            "large":     "freight",
            "regional":  "standard",
            "planning":  "pending",
            "closed":    "cancelled",
            "unknown":   "standard",  # fallback
        }
        for raw_type, expected in cases.items():
            record = ShipmentRecord(id="x", name="Test", brewery_type=raw_type)
            assert record.brewery_type == expected, f"Expected {expected} for input '{raw_type}'"

    def test_state_is_uppercased(self):
        record = ShipmentRecord(id="x", name="Test", state_province="ca")
        assert record.state_province == "CA"

    def test_batch_validation_splits_valid_and_invalid(self, raw_records):
        valid, invalid = validate_records(raw_records)
        # Fixture has 4 valid + 1 invalid (empty id and name)
        assert len(valid) == 4
        assert len(invalid) == 1

    def test_invalid_records_contain_error_info(self, raw_records):
        _, invalid = validate_records(raw_records)
        assert "errors" in invalid[0]
        assert "raw" in invalid[0]

    def test_null_optional_fields_are_accepted(self):
        record = ShipmentRecord(id="min-record", name="Minimal")
        assert record.city is None
        assert record.phone is None
        assert record.latitude is None


# ── Transformer Tests ──────────────────────────────────────────────────────────

class TestTransformer:

    def test_transform_maps_fields_correctly(self, valid_shipment):
        result = transform_record(valid_shipment)
        assert result["shipment_id"] == "test-001"
        assert result["warehouse_name"] == "Test Warehouse"
        assert result["shipment_type"] == "standard"
        assert result["origin_city"] == "Denver"
        assert result["origin_state"] == "CO"

    def test_geo_fields_cast_to_float(self, valid_shipment):
        result = transform_record(valid_shipment)
        assert isinstance(result["geo_lat"], float)
        assert isinstance(result["geo_lng"], float)
        assert result["geo_lat"] == pytest.approx(39.7392)

    def test_geo_available_true_when_coords_present(self, valid_shipment):
        result = transform_record(valid_shipment)
        assert result["geo_available"] is True

    def test_geo_available_false_when_coords_missing(self):
        record = ShipmentRecord(id="no-geo", name="No Geo")
        result = transform_record(record)
        assert result["geo_available"] is False

    def test_has_tracking_url_true_when_url_present(self, valid_shipment):
        result = transform_record(valid_shipment)
        assert result["has_tracking_url"] is True

    def test_has_tracking_url_false_when_url_missing(self):
        record = ShipmentRecord(id="no-url", name="No URL")
        result = transform_record(record)
        assert result["has_tracking_url"] is False

    def test_full_address_assembled_from_parts(self, valid_shipment):
        result = transform_record(valid_shipment)
        assert "Denver" in result["full_address"]
        assert "CO" in result["full_address"]

    def test_summary_stats_totals(self, raw_records):
        valid, _ = validate_records(raw_records)
        transformed = [transform_record(r) for r in valid]
        summary = build_summary_stats(transformed)
        assert summary["total_shipments"] == len(transformed)

    def test_summary_stats_geo_percentage(self, raw_records):
        valid, _ = validate_records(raw_records)
        transformed = [transform_record(r) for r in valid]
        summary = build_summary_stats(transformed)
        assert 0 <= summary["geo_trackable_pct"] <= 100

    def test_summary_by_shipment_type_keys_are_strings(self, raw_records):
        valid, _ = validate_records(raw_records)
        transformed = [transform_record(r) for r in valid]
        summary = build_summary_stats(transformed)
        for key in summary["by_shipment_type"]:
            assert isinstance(key, str)


# ── Integration Test ───────────────────────────────────────────────────────────

class TestPipelineIntegration:

    def test_end_to_end_produces_valid_json(self, raw_records):
        valid, invalid = validate_records(raw_records)

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as tmp:
            tmp_path = tmp.name

        try:
            result = to_dashboard_json(valid, invalid, output_path=tmp_path)

            # Check output structure
            assert "meta" in result
            assert "summary" in result
            assert "shipments" in result
            assert "errors" in result

            # Check meta counts match
            assert result["meta"]["total_valid"] == len(valid)
            assert result["meta"]["total_invalid"] == len(invalid)
            assert result["meta"]["total_fetched"] == len(valid) + len(invalid)

            # Check file was written and is parseable
            with open(tmp_path) as f:
                written = json.load(f)
            assert written["meta"]["total_valid"] == len(valid)

        finally:
            os.unlink(tmp_path)

    def test_shipments_list_length_matches_valid_count(self, raw_records):
        valid, invalid = validate_records(raw_records)

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as tmp:
            tmp_path = tmp.name

        try:
            result = to_dashboard_json(valid, invalid, output_path=tmp_path)
            assert len(result["shipments"]) == len(valid)
        finally:
            os.unlink(tmp_path)
