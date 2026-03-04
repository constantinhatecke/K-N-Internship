"""
API Client for Logistics Data Pipeline
---------------------------------------
Fetches shipment, order, and carrier data from a mock REST API.
Uses Open Brewery DB as a stand-in REST API (public, no auth required),
but the architecture mirrors real logistics APIs (ShipBob, EasyPost, etc.).

For a real environment, swap BASE_URL and endpoints with your provider,
add your API key to .env, and update the auth headers in _get_headers().
"""

import os
import time
import logging
import requests
from typing import Optional
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# In a real environment, this would be your logistics provider's base URL
# e.g. "https://api.easypost.com/v2" or "https://api.shipbob.com/1.0"
BASE_URL = os.getenv("API_BASE_URL", "https://api.openbrewerydb.org/v1")
API_KEY = os.getenv("API_KEY", "mock-api-key-12345")

MAX_RETRIES = 3
RETRY_BACKOFF = 2  # seconds


def _get_headers() -> dict:
    """
    Returns auth headers for the API request.
    In production: swap to Bearer token, API key, or OAuth.
    """
    return {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _request_with_retry(url: str, params: Optional[dict] = None) -> dict | list:
    """
    Makes a GET request with exponential backoff retry logic.
    Handles transient errors (429, 500, 503) gracefully.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info(f"[Attempt {attempt}] Fetching: {url}")
            response = requests.get(url, headers=_get_headers(), params=params, timeout=10)

            if response.status_code == 429:
                wait = RETRY_BACKOFF ** attempt
                logger.warning(f"Rate limited. Waiting {wait}s before retry...")
                time.sleep(wait)
                continue

            response.raise_for_status()
            return response.json()

        except requests.exceptions.Timeout:
            logger.error(f"Request timed out on attempt {attempt}")
        except requests.exceptions.ConnectionError:
            logger.error(f"Connection error on attempt {attempt}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error: {e}")
            raise

        time.sleep(RETRY_BACKOFF ** attempt)

    raise RuntimeError(f"All {MAX_RETRIES} retry attempts failed for {url}")


def fetch_shipments(page: int = 1, per_page: int = 50) -> list[dict]:
    """
    Fetches paginated shipment records.

    In a real logistics API this maps to endpoints like:
      GET /v2/shipments?page=1&per_page=50

    Here we use Open Brewery DB as our mock data source —
    each 'brewery' record is treated as a 'shipment origin warehouse'.
    """
    url = f"{BASE_URL}/breweries"
    params = {"page": page, "per_page": per_page}
    data = _request_with_retry(url, params=params)
    logger.info(f"Fetched {len(data)} shipment records from page {page}")
    return data


def fetch_shipment_by_id(shipment_id: str) -> dict:
    """
    Fetches a single shipment record by ID.
    Maps to: GET /v2/shipments/{id}
    """
    url = f"{BASE_URL}/breweries/{shipment_id}"
    data = _request_with_retry(url)
    logger.info(f"Fetched shipment record: {shipment_id}")
    return data


def fetch_all_shipments(max_pages: int = 3) -> list[dict]:
    """
    Iterates through paginated results and aggregates all shipment records.
    Stops early if a page returns fewer results than per_page (last page).
    """
    all_records = []
    per_page = 50

    for page in range(1, max_pages + 1):
        records = fetch_shipments(page=page, per_page=per_page)
        all_records.extend(records)
        logger.info(f"Accumulated {len(all_records)} total records so far...")

        if len(records) < per_page:
            logger.info("Reached last page of results.")
            break

    return all_records
