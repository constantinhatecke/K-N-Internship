"""
JSON Validator for Logistics Shipment Records
-----------------------------------------------
Uses Pydantic v2 to enforce schema contracts on raw API responses.
Invalid records are logged and skipped rather than crashing the pipeline.

In a real environment, you'd model your carrier's actual fields:
  - tracking_number, carrier_code, estimated_delivery, weight_oz, etc.
"""

import logging
from typing import Optional
from pydantic import BaseModel, field_validator, ValidationError

logger = logging.getLogger(__name__)


class AddressModel(BaseModel):
    """Represents a physical address for a shipment origin or destination."""
    street: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = "US"

    @field_validator("state")
    @classmethod
    def state_must_be_uppercase(cls, v):
        if v:
            return v.upper()
        return v

    @field_validator("postal_code")
    @classmethod
    def validate_postal_code(cls, v):
        if v and not v.replace("-", "").isdigit():
            raise ValueError(f"Invalid postal code format: {v}")
        return v


class ShipmentRecord(BaseModel):
    """
    Validated schema for a single shipment record.

    Maps mock API fields to logistics domain concepts:
      id             → shipment_id
      name           → warehouse_name
      brewery_type   → shipment_type (standard/express/freight)
      city/state     → origin address fields
      latitude       → geo_lat
      longitude      → geo_lng
      phone          → contact_phone
      website_url    → tracking_url
    """
    id: str
    name: str
    brewery_type: Optional[str] = "standard"
    address_1: Optional[str] = None
    address_2: Optional[str] = None
    city: Optional[str] = None
    state_province: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = "US"
    longitude: Optional[float] = None
    latitude: Optional[float] = None
    phone: Optional[str] = None
    website_url: Optional[str] = None

    @field_validator("name")
    @classmethod
    def name_must_not_be_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("Shipment name/ID cannot be empty")
        return v.strip()

    @field_validator("brewery_type")
    @classmethod
    def normalize_shipment_type(cls, v):
        """Maps API values to standardized shipment type codes."""
        type_map = {
            "micro": "express",
            "nano": "same_day",
            "regional": "standard",
            "large": "freight",
            "planning": "pending",
            "bar": "local",
            "contract": "third_party",
            "proprietor": "custom",
            "closed": "cancelled",
        }
        return type_map.get(v, "standard") if v else "standard"

    @field_validator("postal_code")
    @classmethod
    def validate_postal_code(cls, v):
        if v and not v.replace("-", "").replace(" ", "").isdigit():
            logger.warning(f"Non-standard postal code encountered: {v}")
        return v


def validate_records(raw_records: list[dict]) -> tuple[list[ShipmentRecord], list[dict]]:
    """
    Validates a batch of raw API records against the ShipmentRecord schema.

    Returns:
        valid_records   - list of validated ShipmentRecord objects
        invalid_records - list of dicts that failed validation (for audit logging)
    """
    valid = []
    invalid = []

    for record in raw_records:
        try:
            validated = ShipmentRecord(**record)
            valid.append(validated)
        except ValidationError as e:
            logger.warning(f"Validation failed for record ID '{record.get('id', 'UNKNOWN')}': {e}")
            invalid.append({"raw": record, "errors": e.errors()})

    logger.info(f"Validation complete: {len(valid)} valid | {len(invalid)} invalid")
    return valid, invalid
