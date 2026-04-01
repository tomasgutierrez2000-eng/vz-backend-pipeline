from .base import BaseActor


class TripAdvisorActor(BaseActor):
    actor_id = "maxcopell/tripadvisor"

    def build_queries(self, regions: list[str], business_types: list[str]) -> list[dict]:
        queries = []
        for city in regions:
            queries.append({
                "query": f"hotels {city} Venezuela",
                "maxItems": 50,
                "language": "es",
            })
        return queries

    def parse_results(self, items: list[dict]) -> list[dict]:
        parsed = []
        for item in items:
            parsed.append({
                "source": "tripadvisor",
                "tripadvisor_id": item.get("id"),
                "tripadvisor_url": item.get("url"),
                "name": item.get("name"),
                "address": item.get("address"),
                "phone_raw": item.get("phone"),
                "website": item.get("website"),
                "latitude": item.get("latitude"),
                "longitude": item.get("longitude"),
                "tripadvisor_rating": item.get("rating"),
                "tripadvisor_review_count": item.get("reviewsCount"),
                "raw": item,
            })
        return parsed

    def normalize_record(self, record: dict) -> dict:
        record["source_tripadvisor"] = True
        return record
