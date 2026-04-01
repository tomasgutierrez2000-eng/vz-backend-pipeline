from .base import BaseActor


class BookingActor(BaseActor):
    actor_id = "dtrungtin/booking-scraper"

    def build_queries(self, regions: list[str], business_types: list[str]) -> list[dict]:
        queries = []
        for city in regions:
            queries.append({
                "search": f"{city}, Venezuela",
                "maxResults": 50,
                "currency": "USD",
                "language": "es",
            })
        return queries

    def parse_results(self, items: list[dict]) -> list[dict]:
        parsed = []
        for item in items:
            parsed.append({
                "source": "bookingcom",
                "booking_id": item.get("id"),
                "booking_url": item.get("url"),
                "name": item.get("name"),
                "address": item.get("address"),
                "phone_raw": item.get("phone"),
                "latitude": item.get("latitude"),
                "longitude": item.get("longitude"),
                "booking_rating": item.get("reviewScore"),
                "booking_review_count": item.get("reviewCount"),
                "raw": item,
            })
        return parsed

    def normalize_record(self, record: dict) -> dict:
        record["source_bookingcom"] = True
        return record
