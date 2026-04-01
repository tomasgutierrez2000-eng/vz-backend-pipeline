import os
import httpx
import logging
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)

BASE_URL = "https://app.respond.io/api/v1"


class RespondIOClient:
    def __init__(self):
        self.api_key = os.getenv("RESPOND_IO_API_KEY", "")
        self.headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def send_whatsapp(self, phone: str, message: str) -> dict:
        try:
            resp = httpx.post(
                f"{BASE_URL}/message",
                headers=self.headers,
                json={"phone": phone, "message": message, "channel": "whatsapp"},
                timeout=30,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            log.error(f"RespondIO send failed: {e}")
            return {"error": str(e)}

    def send_instagram_dm(self, ig_handle: str, message: str) -> dict:
        try:
            resp = httpx.post(
                f"{BASE_URL}/message",
                headers=self.headers,
                json={"instagram_handle": ig_handle, "message": message, "channel": "instagram"},
                timeout=30,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            log.error(f"RespondIO Instagram DM failed: {e}")
            return {"error": str(e)}
