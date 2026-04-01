"""Instagram Post History Scraper.

For businesses already in the CRM with an IG handle, scrapes their recent posts
to understand content themes, engagement rates, and audience interaction.
"""
import re
from collections import Counter
from datetime import datetime, timezone

from .base import BaseActor

HASHTAG_RE = re.compile(r"#(\w+)")

THEME_KEYWORDS = {
    "naturaleza": ["naturaleza", "playa", "mar", "montaña", "selva", "laguna", "rio", "waterfall"],
    "gastronomia": ["comida", "food", "plato", "cena", "almuerzo", "desayuno", "gastronomia", "sabor"],
    "aventura": ["aventura", "adrenalina", "escalada", "senderismo", "buceo", "kitesurf", "parapente"],
    "familia": ["familia", "niños", "kids", "family", "vacaciones en familia"],
    "romantico": ["romantico", "pareja", "honeymoon", "luna de miel", "amor"],
    "cultura": ["cultura", "historia", "colonial", "patrimonio", "arte", "folklore"],
    "alojamiento": ["habitacion", "suite", "piscina", "descanso", "check-in", "hospedaje"],
    "tours": ["tour", "excursion", "paquete", "viaje", "guia", "transfer"],
    "oferta": ["oferta", "descuento", "promocion", "promo", "precio", "disponibilidad"],
}


class InstagramPostsActor(BaseActor):
    """Scrapes the last 12 posts per IG account to build a content profile."""

    actor_id = "apify/instagram-scraper"

    def build_queries(self, handles: list[str], business_types: list[str] = None) -> list[dict]:
        """Build one query per handle (batched into groups of 10 for efficiency)."""
        queries = []
        batch_size = 10
        for i in range(0, len(handles), batch_size):
            batch = handles[i : i + batch_size]
            queries.append({
                "directUrls": [f"https://www.instagram.com/{h}/" for h in batch],
                "resultsType": "posts",
                "resultsLimit": 12,
                "searchType": "user",
            })
        return queries

    def parse_results(self, items: list[dict]) -> list[dict]:
        """Group posts by owner handle."""
        by_handle: dict[str, list[dict]] = {}

        for item in items:
            handle = (
                item.get("ownerUsername")
                or item.get("username")
                or (item.get("owner") or {}).get("username")
            )
            if not handle:
                continue
            by_handle.setdefault(handle, []).append(item)

        parsed = []
        for handle, posts in by_handle.items():
            parsed.append({
                "ig_handle": handle,
                "posts": posts,
            })
        return parsed

    def normalize_record(self, record: dict) -> dict:
        """Compute engagement metrics and content themes from post list."""
        posts = record.get("posts", [])
        if not posts:
            return {"ig_handle": record.get("ig_handle"), "ig_content_profile": None}

        total_likes = 0
        total_comments = 0
        all_hashtags: list[str] = []
        post_timestamps: list[datetime] = []
        theme_hits: Counter = Counter()
        post_details = []

        for post in posts:
            likes = post.get("likesCount") or post.get("likes_count") or 0
            comments = post.get("commentsCount") or post.get("comments_count") or 0
            caption = post.get("caption") or post.get("text") or ""
            ts_raw = post.get("timestamp") or post.get("taken_at_timestamp")
            media_type = post.get("type") or ("video" if post.get("isVideo") else "photo")

            total_likes += likes
            total_comments += comments

            hashtags = HASHTAG_RE.findall(caption.lower())
            all_hashtags.extend(hashtags)

            caption_lower = caption.lower()
            for theme, keywords in THEME_KEYWORDS.items():
                if any(kw in caption_lower for kw in keywords):
                    theme_hits[theme] += 1

            if ts_raw:
                try:
                    if isinstance(ts_raw, (int, float)):
                        dt = datetime.fromtimestamp(ts_raw, tz=timezone.utc)
                    else:
                        dt = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
                    post_timestamps.append(dt)
                except (ValueError, OSError):
                    pass

            loc = post.get("locationName") or (post.get("location") or {}).get("name")
            post_details.append({
                "timestamp": ts_raw,
                "caption_snippet": caption[:120],
                "like_count": likes,
                "comment_count": comments,
                "type": media_type,
                "location_tag": loc,
            })

        n = len(posts)
        followers = record.get("followers", 1) or 1
        avg_engagement = round((total_likes + total_comments) / n / followers * 100, 4) if n else 0.0

        # Posting frequency: posts per week over the span of scraped posts
        posting_frequency = 0.0
        if len(post_timestamps) >= 2:
            post_timestamps.sort(reverse=True)
            span_days = (post_timestamps[0] - post_timestamps[-1]).days or 1
            posting_frequency = round(len(post_timestamps) / (span_days / 7), 2)

        top_hashtags = [tag for tag, _ in Counter(all_hashtags).most_common(10)]
        content_themes = [theme for theme, _ in theme_hits.most_common(3)]

        return {
            "ig_handle": record.get("ig_handle"),
            "ig_avg_engagement_rate": avg_engagement,
            "ig_posting_frequency": posting_frequency,
            "ig_content_themes": content_themes,
            "ig_content_profile": {
                "post_count_scraped": n,
                "avg_likes": round(total_likes / n, 1) if n else 0,
                "avg_comments": round(total_comments / n, 1) if n else 0,
                "top_hashtags": top_hashtags,
                "content_themes": content_themes,
                "posts": post_details,
            },
        }
