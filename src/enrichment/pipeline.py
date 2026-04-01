import logging
from sqlalchemy.orm import Session
from src.db.connection import get_session
from src.db.models import Business

log = logging.getLogger(__name__)


class EnrichmentPipeline:
    def __init__(self, config: dict):
        self.config = config

    def run(self, limit: int = 100) -> dict:
        stats = {"whatsapp": 0, "instagram": 0, "website": 0, "errors": 0}
        with get_session() as session:
            businesses = (
                session.query(Business)
                .filter(
                    Business.is_active == True,
                    Business.whatsapp_verified == False,
                )
                .order_by(Business.score.desc())
                .limit(limit)
                .all()
            )
            for biz in businesses:
                try:
                    if biz.phone_e164:
                        from src.enrichment.providers.whatsapp import check_whatsapp
                        result = check_whatsapp(biz.phone_e164, self.config)
                        if result:
                            biz.whatsapp_verified = True
                            biz.whatsapp_number = biz.phone_e164
                            stats["whatsapp"] += 1

                    if biz.ig_handle and not biz.ig_followers:
                        from src.enrichment.providers.instagram import fetch_ig_profile
                        profile = fetch_ig_profile(biz.ig_handle, self.config)
                        if profile:
                            biz.ig_followers = profile.get("followers")
                            biz.ig_following = profile.get("following")
                            biz.ig_post_count = profile.get("posts")
                            biz.ig_bio = profile.get("bio")
                            stats["instagram"] += 1

                    if biz.website and not biz.email:
                        from src.enrichment.providers.website import scrape_website
                        data = scrape_website(biz.website)
                        if data.get("email"):
                            biz.email = data["email"]
                        if data.get("ig_handle") and not biz.ig_handle:
                            biz.ig_handle = data["ig_handle"]
                        stats["website"] += 1

                except Exception as e:
                    log.error(f"Enrichment error for {biz.id}: {e}")
                    stats["errors"] += 1

            session.commit()
        return stats
