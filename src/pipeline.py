"""
Logistics Data Pipeline — Orchestrator
----------------------------------------
Entry point that ties together:
  1. API fetch     (src/api/client.py)
  2. Validation    (src/parsers/validator.py)
  3. Transform     (src/transformers/transform.py)

Usage:
  python -m src.pipeline                     # Run with defaults
  python -m src.pipeline --pages 5           # Fetch more pages
  python -m src.pipeline --output custom.json
"""

import json
import logging
import argparse
import os
from datetime import datetime

from src.api.client import fetch_all_shipments
from src.parsers.validator import validate_records
from src.transformers.transform import to_dashboard_json

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("pipeline")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Logistics Data Pipeline — fetch, validate, and transform shipment data"
    )
    parser.add_argument(
        "--pages", type=int, default=2,
        help="Number of API pages to fetch (default: 2, ~100 records)"
    )
    parser.add_argument(
        "--output", type=str, default="data/processed/dashboard_output.json",
        help="Output path for dashboard JSON"
    )
    parser.add_argument(
        "--save-raw", action="store_true",
        help="Save raw API response to data/raw/ for debugging"
    )
    return parser.parse_args()


def run(pages: int = 2, output_path: str = "data/processed/dashboard_output.json", save_raw: bool = False):
    logger.info("=" * 60)
    logger.info("  LOGISTICS DATA PIPELINE — STARTING")
    logger.info("=" * 60)

    # ── Step 1: Fetch ──────────────────────────────────────────────
    logger.info(f"STEP 1/3 | Fetching up to {pages} pages from API...")
    raw_records = fetch_all_shipments(max_pages=pages)
    logger.info(f"          Fetched {len(raw_records)} raw records")

    if save_raw:
        os.makedirs("data/raw", exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        raw_path = f"data/raw/raw_{ts}.json"
        with open(raw_path, "w") as f:
            json.dump(raw_records, f, indent=2)
        logger.info(f"          Raw response saved to {raw_path}")

    # ── Step 2: Validate ───────────────────────────────────────────
    logger.info("STEP 2/3 | Validating and parsing records...")
    valid_records, invalid_records = validate_records(raw_records)

    # ── Step 3: Transform & Output ─────────────────────────────────
    logger.info("STEP 3/3 | Transforming to dashboard JSON...")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    result = to_dashboard_json(valid_records, invalid_records, output_path)

    # ── Summary ────────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("  PIPELINE COMPLETE")
    logger.info(f"  Total fetched : {result['meta']['total_fetched']}")
    logger.info(f"  Valid records : {result['meta']['total_valid']}")
    logger.info(f"  Invalid       : {result['meta']['total_invalid']}")
    logger.info(f"  Output        : {output_path}")
    logger.info("=" * 60)

    return result


if __name__ == "__main__":
    args = parse_args()
    run(pages=args.pages, output_path=args.output, save_raw=args.save_raw)
