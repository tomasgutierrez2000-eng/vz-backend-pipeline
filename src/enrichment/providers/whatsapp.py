import os
import logging
from apify_client import ApifyClient
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)


def check_whatsapp(phone_e164: str, config: dict) -> bool:
    """Check if a phone number has WhatsApp using Apify actor."""
    try:
        client = ApifyClient(os.getenv("APIFY_TOKEN"))
        actor_id = config.get("apify", {}).get("actors", {}).get("whatsapp_checker", "watools/whatsapp-profile-checker")
        run = client.actor(actor_id).call(run_input={
            "phoneNumbers": [phone_e164.lstrip("+")],
        })
        items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
        for item in items:
            if item.get("phoneNumber") == phone_e164.lstrip("+"):
                return item.get("hasWhatsApp", False)
    except Exception as e:
        log.error(f"WhatsApp check failed for {phone_e164}: {e}")
    return False
