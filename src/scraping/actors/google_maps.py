from itertools import product
from .base import BaseActor


class GoogleMapsActor(BaseActor):
    actor_id = "compass/crawler-google-places"

    def build_queries(self, regions: list[str], business_types: list[str]) -> list[dict]:
        queries = []
        for btype, city in product(business_types, regions):
            queries.append({
                "searchStringsArray": [f"{btype} {city} Venezuela"],
                "maxReviews": 0,
                "exportPlaceUrls": False,
                "language": "es",
                "maxCrawledPlacesPerSearch": 50,
            })
        return queries

    def parse_results(self, items: list[dict]) -> list[dict]:
        parsed = []
        for item in items:
            parsed.append({
                "source": "google_maps",
                "google_place_id": item.get("placeId"),
                "name": item.get("title"),
                "address": item.get("address"),
                "city": item.get("city"),
                "state": item.get("state"),
                "phone_raw": item.get("phone"),
                "website": item.get("website"),
                "latitude": item.get("location", {}).get("lat"),
                "longitude": item.get("location", {}).get("lng"),
                "google_rating": item.get("totalScore"),
                "google_review_count": item.get("reviewsCount"),
                "google_maps_url": item.get("url"),
                "category": item.get("categoryName"),
                "raw": item,
            })
        return parsed

    def normalize_record(self, record: dict) -> dict:
        record["source_google"] = True
        return record
