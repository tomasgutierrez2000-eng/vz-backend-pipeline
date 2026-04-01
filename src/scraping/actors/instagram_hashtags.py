"""Instagram Hashtag Scraper for discovering hospitality businesses.

Discovers Venezuelan hospitality businesses by scraping posts from relevant
tourism and accommodation hashtags like #posadavenezuela, #losroques, etc.
"""
import re
from .base import BaseActor

HOSPITALITY_KEYWORDS = [
    "posada", "hotel", "hospedaje", "alojamiento", "casa vacacional",
    "tours", "tour ", "restaurante", "transfer", "buceo", "diving",
    "kitesurf", "parapente", "excursion", "camping", "alquiler",
    "cabaña", "cabana", "suite", "resort", "lodge", "hostel",
    "bed and breakfast", "b&b", "pension", "pensión",
]

PHONE_RE = re.compile(
    r"(?:\+58|0058|0)?\s*(?:4(?:1[246]|2[46])\d{7}|2\d{9})",
)
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
URL_RE = re.compile(r"https?://[^\s]+|www\.[^\s]+")


class InstagramHashtagActor(BaseActor):
    """Discovers hospitality businesses via Instagram hashtag posts."""

    actor_id = "apify/instagram-scraper"

    def build_queries(self, regions: list[str] = None, business_types: list[str] = None) -> list[dict]:
        """Build one query per hashtag. Ignores regions param (uses config hashtags)."""
        tags = self.config.get("instagram_hashtags", [])

        queries = []
        for tag in tags:
            # Remove # if present
            tag_clean = tag.lstrip("#")
            queries.append({
                "directUrls": [f"https://www.instagram.com/explore/tags/{tag_clean}/"],
                "resultsType": "posts",
                "resultsLimit": 200,
                "searchType": "hashtag",
                "searchLimit": 1,
                "_hashtag": tag_clean,
                "_source": "hashtag",
            })

        return queries

    def parse_results(self, items: list[dict]) -> list[dict]:
        """Extract owner profiles from hashtag posts."""
        parsed = []
        seen_handles = set()

        for item in items:
            # Posts have ownerUsername; profile results have username
            handle = (
                item.get("ownerUsername")
                or item.get("username")
                or (item.get("owner") or {}).get("username")
            )
            if not handle or handle in seen_handles:
                continue
            seen_handles.add(handle)

            bio = item.get("biography") or item.get("bio") or ""
            record = {
                "source": "instagram_hashtag",
                "ig_handle": handle,
                "ig_profile_url": f"https://www.instagram.com/{handle}/",
                "display_name": item.get("fullName") or item.get("full_name") or "",
                "bio": bio,
                "follower_count": item.get("followersCount") or item.get("followers_count") or 0,
                "following_count": item.get("followsCount") or item.get("follows_count") or 0,
                "post_count": item.get("postsCount") or item.get("posts_count") or 0,
                "is_business_account": item.get("isBusinessAccount") or item.get("is_business") or False,
                "category": item.get("businessCategoryName") or item.get("category") or "",
                "external_url": item.get("externalUrl") or item.get("external_url") or "",
                "profile_pic_url": item.get("profilePicUrl") or item.get("profile_pic_url") or "",
                # Post-level context
                "caption": item.get("caption") or item.get("text") or "",
                "like_count": item.get("likesCount") or item.get("likes_count") or 0,
                "comment_count": item.get("commentsCount") or item.get("comments_count") or 0,
                "last_post_date": item.get("timestamp") or item.get("taken_at_timestamp"),
                "raw": item,
            }
            parsed.append(record)

        return parsed

    def normalize_record(self, record: dict) -> dict:
        """Normalize a hashtag post owner record."""
        bio = record.get("bio", "") or ""
        category = record.get("category", "") or ""
        caption = record.get("caption", "") or ""
        combined_text = f"{bio} {category} {caption}".lower()

        is_hospitality = any(kw in combined_text for kw in HOSPITALITY_KEYWORDS)

        phones = PHONE_RE.findall(bio)
        emails = EMAIL_RE.findall(bio)
        urls = URL_RE.findall(bio)

        external_url = record.get("external_url") or (urls[0] if urls else None)

        return {
            "source_instagram": True,
            "ig_discovered_via": "hashtag",
            "ig_handle": record.get("ig_handle"),
            "ig_profile_url": record.get("ig_profile_url"),
            "ig_bio": bio,
            "ig_followers": record.get("follower_count") or 0,
            "ig_following": record.get("following_count") or 0,
            "ig_post_count": record.get("post_count") or 0,
            "ig_verified": record.get("is_business_account", False),
            "name": record.get("display_name") or record.get("ig_handle"),
            "category": category,
            "website": external_url,
            "phone_raw": phones[0] if phones else None,
            "email": emails[0] if emails else None,
            "_is_hospitality": is_hospitality,
            "raw_data": record.get("raw"),
        }
