"""
Data Transformer for Logistics Pipeline
-----------------------------------------
Converts validated Pydantic models into structured, dashboard-ready JSON.

Transformations include:
  - Flattening nested fields
  - Type casting (lat/lng to float)
  - Enrichment (derived fields like has_tracking, geo_available)
  - Aggregation (summary stats per shipment_type, state)
  - Final output schema optimized for dashboard consumption
"""

import json
import logging
from datetime import datetime, timezone
from collections import defaultdict
from typing import Any
from src.parsers.validator import ShipmentRecord

logger = logging.getLogger(__name__)


def _safe_float(value: Any, default: float = 0.0) -> float:
    """Safely converts a value to float, returning default on failure."""
    try:
        return float(value) if value is not None else default
    except (ValueError, TypeError):
        return default


def transform_record(record: ShipmentRecord) -> dict:
    """
    Transforms a single validated ShipmentRecord into a flat,
    dashboard-friendly dictionary.

    Derived fields added:
      - has_tracking_url: bool
      - has_contact:      bool
      - geo_available:    bool
      - geo_lat/geo_lng:  float (cast from string)
      - full_address:     string (assembled from parts)
    """
    geo_lat = _safe_float(record.latitude)
    geo_lng = _safe_float(record.longitude)

    address_parts = filter(None, [
        record.address_1,
        record.address_2,
        record.city,
        record.state_province,
        record.postal_code,
        record.country,
    ])
    full_address = ", ".join(address_parts)

    return {
        "shipment_id":       record.id,
        "warehouse_name":    record.name,
        "shipment_type":     record.brewery_type,
        "origin_city":       record.city or "Unknown",
        "origin_state":      record.state_province or "Unknown",
        "origin_country":    record.country or "US",
        "postal_code":       record.postal_code,
        "full_address":      full_address or None,
        "geo_lat":           geo_lat,
        "geo_lng":           geo_lng,
        "geo_available":     geo_lat != 0.0 and geo_lng != 0.0,
        "contact_phone":     record.phone,
        "has_contact":       bool(record.phone),
        "tracking_url":      record.website_url,
        "has_tracking_url":  bool(record.website_url),
    }


def build_summary_stats(transformed: list[dict]) -> dict:
    """
    Builds aggregated summary statistics for the dashboard overview panel.

    Returns counts broken down by:
      - shipment_type (express, freight, standard, etc.)
      - origin_state
      - geo availability
      - contact availability
    """
    by_type = defaultdict(int)
    by_state = defaultdict(int)
    geo_count = 0
    contact_count = 0

    for record in transformed:
        by_type[record["shipment_type"]] += 1
        by_state[record["origin_state"]] += 1
        if record["geo_available"]:
            geo_count += 1
        if record["has_contact"]:
            contact_count += 1

    return {
        "total_shipments":        len(transformed),
        "by_shipment_type":       dict(sorted(by_type.items(), key=lambda x: -x[1])),
        "by_origin_state":        dict(sorted(by_state.items(), key=lambda x: -x[1])[:10]),
        "geo_trackable_count":    geo_count,
        "geo_trackable_pct":      round(geo_count / len(transformed) * 100, 1) if transformed else 0,
        "has_contact_count":      contact_count,
        "has_contact_pct":        round(contact_count / len(transformed) * 100, 1) if transformed else 0,
    }


def to_dashboard_json(
    valid_records: list[ShipmentRecord],
    invalid_records: list[dict],
    output_path: str = "data/processed/dashboard_output.json"
) -> dict:
    """
    Runs the full transformation pass and writes dashboard-ready JSON.

    Output structure:
    {
      "meta":      { pipeline run info },
      "summary":   { aggregated KPIs },
      "shipments": [ ...flat record dicts ],
      "errors":    [ ...invalid records for audit ]
    }
    """
    logger.info(f"Transforming {len(valid_records)} validated records...")

    transformed = [transform_record(r) for r in valid_records]
    summary = build_summary_stats(transformed)

    output = {
        "meta": {
            "pipeline_version":  "1.0.0",
            "generated_at":      datetime.now(timezone.utc).isoformat(),
            "total_fetched":     len(valid_records) + len(invalid_records),
            "total_valid":       len(valid_records),
            "total_invalid":     len(invalid_records),
            "source_api":        "openbrewerydb.org (mock)",
        },
        "summary":   summary,
        "shipments": transformed,
        "errors":    invalid_records,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    logger.info(f"Dashboard JSON written to: {output_path}")
    return output
