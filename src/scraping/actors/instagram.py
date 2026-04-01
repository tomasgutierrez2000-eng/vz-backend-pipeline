from .base import BaseActor


class InstagramHashtagActor(BaseActor):
    actor_id = "apify/instagram-hashtag-scraper"

    def build_queries(self, regions: list[str], business_types: list[str]) -> list[dict]:
        hashtags = [
            "posadavenezuela", "turismovenezuela", "losroques",
            "islamargarita", "canaima", "meridavenezuela", "choroni",
            "morrocoy", "venezuelatravel", "hospedajevenezuela",
        ]
        return [{"hashtags": hashtags, "resultsLimit": 100}]

    def parse_results(self, items: list[dict]) -> list[dict]:
        parsed = []
        for item in items:
            owner = item.get("ownerUsername") or item.get("owner", {}).get("username")
            if not owner:
                continue
            parsed.append({
                "source": "instagram",
                "ig_handle": owner,
                "ig_profile_url": f"https://www.instagram.com/{owner}/",
                "raw": item,
            })
        return parsed

    def normalize_record(self, record: dict) -> dict:
        record["source_instagram"] = True
        return record
