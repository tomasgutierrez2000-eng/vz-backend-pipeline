import os
import logging
from apify_client import ApifyClient
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)


def fetch_ig_profile(handle: str, config: dict) -> dict:
    """Fetch Instagram profile data using Apify actor."""
    try:
        client = ApifyClient(os.getenv("APIFY_TOKEN"))
        actor_id = config.get("apify", {}).get("actors", {}).get("instagram_profile", "apify/instagram-profile-scraper")
        run = client.actor(actor_id).call(run_input={
            "usernames": [handle],
        })
        items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
        if items:
            item = items[0]
            return {
                "followers": item.get("followersCount"),
                "following": item.get("followsCount"),
                "posts": item.get("postsCount"),
                "bio": item.get("biography"),
                "verified": item.get("verified", False),
            }
    except Exception as e:
        log.error(f"Instagram profile fetch failed for @{handle}: {e}")
    return {}
