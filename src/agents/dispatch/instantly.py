import os
import httpx
import logging
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)

BASE_URL = "https://api.instantly.ai/api/v1"


class InstantlyClient:
    def __init__(self):
        self.api_key = os.getenv("INSTANTLY_API_KEY", "")

    def send_email(self, to_email: str, subject: str, body: str, from_name: str = "SuperApp Venezuela") -> dict:
        try:
            resp = httpx.post(
                f"{BASE_URL}/lead/add",
                params={"api_key": self.api_key},
                json={
                    "email": to_email,
                    "personalization": body,
                    "custom_variables": {"subject": subject, "from_name": from_name},
                },
                timeout=30,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            log.error(f"Instantly send failed: {e}")
            return {"error": str(e)}
