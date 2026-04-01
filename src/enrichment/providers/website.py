import re
import logging
import httpx

log = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
IG_RE = re.compile(r"instagram\.com/([A-Za-z0-9_.]+)")


def scrape_website(url: str) -> dict:
    """Scrape a website homepage for contact info."""
    if not url.startswith("http"):
        url = f"https://{url}"
    try:
        resp = httpx.get(url, timeout=15, follow_redirects=True,
                         headers={"User-Agent": "Mozilla/5.0 (compatible; VZPipeline/1.0)"})
        text = resp.text
        emails = EMAIL_RE.findall(text)
        ig_handles = IG_RE.findall(text)
        return {
            "email": emails[0] if emails else None,
            "ig_handle": ig_handles[0].lower() if ig_handles else None,
        }
    except Exception as e:
        log.error(f"Website scrape failed for {url}: {e}")
    return {}
