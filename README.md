# Logistics Data Pipeline

A production-grade ETL pipeline that fetches operational/logistics data from a REST API, validates and parses JSON responses using Pydantic, and transforms records into structured, dashboard-ready JSON output.

![CI](https://github.com/YOUR_USERNAME/logistics-pipeline/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)

---

## What This Demonstrates

| Concept | Implementation |
|---|---|
| REST API integration | `requests` with retry logic + exponential backoff |
| Pagination handling | Iterates API pages, stops at last page automatically |
| JSON schema validation | Pydantic v2 models with custom field validators |
| Data transformation | Field mapping, type casting, derived fields |
| Aggregation | Summary stats (by shipment type, state, geo coverage) |
| Structured output | Dashboard-ready JSON with meta + KPIs + records |
| Error handling | Invalid records logged and isolated, pipeline never crashes |
| Testing | `pytest` unit + integration tests with fixture data |
| CI/CD | GitHub Actions runs tests on every push and PR |
| Config management | `.env` for secrets, never hardcoded |

---

## Project Structure

```
logistics-pipeline/
├── src/
│   ├── api/
│   │   └── client.py          # API fetching, retry logic, pagination
│   ├── parsers/
│   │   └── validator.py       # Pydantic schema validation
│   ├── transformers/
│   │   └── transform.py       # Data transformation & aggregation
│   └── pipeline.py            # Main orchestrator (CLI entry point)
├── tests/
│   ├── fixtures/
│   │   └── sample_shipments.json   # Mock data (no live API needed for tests)
│   └── test_pipeline.py       # 20+ unit & integration tests
├── data/
│   ├── raw/                   # Raw API responses (gitignored)
│   └── processed/             # Transformed output (gitignored)
├── .github/
│   └── workflows/ci.yml       # GitHub Actions CI
├── .env.example               # Environment variable template
├── requirements.txt
└── README.md
```

---

## Quickstart

```bash
# 1. Clone and install
git clone https://github.com/YOUR_USERNAME/logistics-pipeline.git
cd logistics-pipeline
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your API credentials

# 3. Run the pipeline
python -m src.pipeline

# Fetch more data
python -m src.pipeline --pages 5

# Save raw API response for debugging
python -m src.pipeline --save-raw

# Custom output path
python -m src.pipeline --output my_output.json
```

---

## Output Format

The pipeline writes a structured JSON file:

```json
{
  "meta": {
    "pipeline_version": "1.0.0",
    "generated_at": "2025-01-15T10:30:00Z",
    "total_fetched": 100,
    "total_valid": 97,
    "total_invalid": 3,
    "source_api": "openbrewerydb.org (mock)"
  },
  "summary": {
    "total_shipments": 97,
    "by_shipment_type": { "standard": 42, "express": 28, "freight": 15 },
    "by_origin_state": { "CA": 12, "TX": 9, "NY": 8 },
    "geo_trackable_count": 81,
    "geo_trackable_pct": 83.5,
    "has_contact_count": 64,
    "has_contact_pct": 66.0
  },
  "shipments": [
    {
      "shipment_id": "...",
      "warehouse_name": "...",
      "shipment_type": "standard",
      "origin_city": "Chicago",
      "origin_state": "IL",
      "geo_lat": 41.8781,
      "geo_lng": -87.6298,
      "geo_available": true,
      "has_tracking_url": true,
      ...
    }
  ],
  "errors": []
}
```

---

## Running Tests

```bash
# Run all tests
pytest tests/ -v

# With coverage report
pytest tests/ -v --cov=src --cov-report=term-missing
```

Tests use fixture data (`tests/fixtures/sample_shipments.json`) so no live API connection is needed.

---

## Adapting to a Real API

To connect a production logistics API (EasyPost, ShipBob, ShipStation, etc.):

1. Update `API_BASE_URL` in your `.env` file
2. In `src/api/client.py`, update `_get_headers()` with your auth method
3. Update `fetch_shipments()` endpoint path and query params
4. In `src/parsers/validator.py`, remodel `ShipmentRecord` fields to match your API's response schema
5. Update `src/transformers/transform.py` field mappings accordingly

---

## Tech Stack

- **Python 3.11+**
- **requests** — HTTP client
- **Pydantic v2** — data validation and schema enforcement
- **python-dotenv** — environment config
- **pytest + pytest-cov** — testing and coverage
- **GitHub Actions** — CI/CD
