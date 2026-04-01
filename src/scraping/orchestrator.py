import os
import time
import logging
from datetime import datetime
from typing import Optional

from apify_client import ApifyClient
from dotenv import load_dotenv
from sqlalchemy.orm import Session

from src.db.connection import get_session
from src.db.models import Business, RawScrapeResult, ScrapeRun
from src.scraping.normalizer import normalize_record
from src.scraping.dedup import deduplicate, merge_fields

load_dotenv()
log = logging.getLogger(__name__)


class ScrapingOrchestrator:
    def __init__(self, config: dict):
        self.config = config
        self.client = ApifyClient(os.getenv("APIFY_TOKEN"))
        self.max_concurrent = config.get("apify", {}).get("max_concurrent_actors", 1)
        self.poll_interval = config.get("apify", {}).get("poll_interval_seconds", 30)
        self.max_retries = config.get("apify", {}).get("max_retries", 2)

    def run_actor(self, actor_id: str, actor_input: dict, run_name: str = "") -> Optional[list[dict]]:
        """Run an Apify actor and return its dataset items."""
        attempt = 0
        while attempt <= self.max_retries:
            try:
                log.info(f"Starting actor {actor_id} (attempt {attempt + 1})")
                run = self.client.actor(actor_id).call(run_input=actor_input)
                run_id = run["id"]
                log.info(f"Actor run started: {run_id}")

                # Poll until finished
                while True:
                    run_info = self.client.run(run_id).get()
                    status = run_info["status"]
                    if status in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
                        break
                    log.debug(f"Run {run_id} status: {status}")
                    time.sleep(self.poll_interval)

                if status != "SUCCEEDED":
                    log.error(f"Actor run {run_id} ended with status: {status}")
                    attempt += 1
                    continue

                items = list(self.client.dataset(run["defaultDatasetId"]).iterate_items())
                log.info(f"Actor {actor_id} returned {len(items)} items")
                return items

            except Exception as e:
                log.error(f"Actor {actor_id} failed: {e}")
                attempt += 1
                if attempt <= self.max_retries:
                    time.sleep(5 * attempt)

        return None

    def process_and_store(self, items: list[dict], source: str, actor_instance,
                          run_id: str, session: Session) -> tuple[int, int]:
        """Normalize, dedup, and store items. Returns (inserted, merged)."""
        inserted = merged = 0
        seen_dedupe_keys = set()

        parsed = actor_instance.parse_results(items)
        for raw in parsed:
            try:
                normalized = normalize_record(raw)

                # Skip if we've already seen this dedup_key in this batch
                dk = normalized.get("dedupe_key")
                if dk and dk in seen_dedupe_keys:
                    log.debug(f"Skipping duplicate dedupe_key in batch: {dk}")
                    continue
                if dk:
                    seen_dedupe_keys.add(dk)

                existing_id, action = deduplicate(normalized, session)

                raw_result = RawScrapeResult(
                    scrape_run_id=run_id,
                    source=source,
                    raw_json=raw.get("raw", {}),
                    normalized_json=normalized,
                    status="processed",
                )

                if action == "insert":
                    biz = Business(
                        name=normalized.get("name", ""),
                        name_normalized=normalized.get("name_normalized"),
                        dedupe_key=normalized.get("dedupe_key"),
                        business_type=normalized.get("business_type"),
                        category=normalized.get("category"),
                        region=normalized.get("region"),
                        city=normalized.get("city"),
                        state=normalized.get("state"),
                        address=normalized.get("address"),
                        latitude=normalized.get("latitude"),
                        longitude=normalized.get("longitude"),
                        phone_raw=normalized.get("phone_raw"),
                        phone_e164=normalized.get("phone_e164"),
                        email=normalized.get("email"),
                        website=normalized.get("website"),
                        ig_handle=normalized.get("ig_handle"),
                        ig_profile_url=normalized.get("ig_profile_url"),
                        google_place_id=normalized.get("google_place_id"),
                        google_maps_url=normalized.get("google_maps_url"),
                        google_rating=normalized.get("google_rating"),
                        google_review_count=normalized.get("google_review_count"),
                        tripadvisor_id=normalized.get("tripadvisor_id"),
                        tripadvisor_url=normalized.get("tripadvisor_url"),
                        tripadvisor_rating=normalized.get("tripadvisor_rating"),
                        tripadvisor_review_count=normalized.get("tripadvisor_review_count"),
                        booking_id=normalized.get("booking_id"),
                        booking_url=normalized.get("booking_url"),
                        booking_rating=normalized.get("booking_rating"),
                        booking_review_count=normalized.get("booking_review_count"),
                        source_google=normalized.get("source_google", False),
                        source_tripadvisor=normalized.get("source_tripadvisor", False),
                        source_bookingcom=normalized.get("source_bookingcom", False),
                        source_instagram=normalized.get("source_instagram", False),
                        raw_data=raw.get("raw", {}),
                    )
                    session.add(biz)
                    raw_result.business_id = biz.id
                    inserted += 1

                elif action == "merge" and existing_id:
                    existing = session.get(Business, existing_id)
                    if existing:
                        merge_fields(existing, normalized)
                        raw_result.business_id = existing_id
                        merged += 1

                session.add(raw_result)

            except Exception as e:
                log.error(f"Failed to process record: {e}")
                continue

        session.commit()
        return inserted, merged

    def run_scrape(self, actor_class, regions: list[str], business_types: list[str]) -> dict:
        """Run a full scrape for an actor across all region/type combinations."""
        actor_instance = actor_class(self.config)
        queries = actor_instance.build_queries(regions, business_types)
        total_inserted = total_merged = 0

        with get_session() as session:
            for query in queries:
                run_record = ScrapeRun(
                    actor_name=actor_instance.actor_id,
                    region=query.get("region"),
                    city=query.get("city"),
                    business_type=query.get("business_type"),
                )
                session.add(run_record)
                session.flush()

                items = self.run_actor(actor_instance.actor_id, query)
                if items is None:
                    run_record.status = "failed"
                    session.commit()
                    continue

                ins, mer = self.process_and_store(
                    items, actor_instance.actor_id, actor_instance,
                    run_record.id, session
                )
                run_record.status = "succeeded"
                run_record.completed_at = datetime.utcnow()
                run_record.records_found = len(items)
                run_record.records_inserted = ins
                run_record.records_merged = mer
                session.commit()

                total_inserted += ins
                total_merged += mer

        return {"inserted": total_inserted, "merged": total_merged}
