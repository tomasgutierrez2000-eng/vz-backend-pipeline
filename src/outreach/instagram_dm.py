"""Instagram DM Outreach Manager.

Manages Instagram DM outreach with three modes:
1. Manual Queue: Generates DM text, user copy-pastes (safest, current default)
2. Instagram Messaging API: For approved Meta Business accounts (future)
3. Browser automation: Via Apify IG DM actors (gray area, use with caution)

The system generates personalized DMs for each business, queues them,
and tracks delivery status.
"""
from __future__ import annotations

import logging
import webbrowser
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.table import Table

logger = logging.getLogger(__name__)
console = Console()

PROMPT_PATH = Path(__file__).parent.parent.parent / "config/prompts/instagram_dm_system.txt"


# ---------------------------------------------------------------------------
# Abstract sender interface
# ---------------------------------------------------------------------------

class DMSender(ABC):
    """Abstract interface for sending Instagram DMs."""

    @abstractmethod
    def send_dm(self, handle: str, message: str) -> bool:
        """Send a DM to the given handle. Returns True on success."""
        ...


class ManualDMSender(DMSender):
    """Queues for manual sending — opens profile in browser, copies text."""

    def send_dm(self, handle: str, message: str) -> bool:
        url = f"https://www.instagram.com/{handle}/"
        webbrowser.open(url)
        try:
            import pyperclip
            pyperclip.copy(message)
            console.print(f"[green]Copied DM text to clipboard.[/] Profile opened: {url}")
        except ImportError:
            console.print(f"[yellow]Install pyperclip for clipboard support.[/] Profile: {url}")
            console.print(f"\n[bold]Message:[/]\n{message}\n")
        return True


class MetaAPISender(DMSender):
    """Sends via Instagram Messaging API (requires Meta Business approval)."""

    def __init__(self, access_token: str, ig_user_id: str):
        self.access_token = access_token
        self.ig_user_id = ig_user_id

    def send_dm(self, handle: str, message: str) -> bool:
        raise NotImplementedError("Meta API sender not yet implemented.")


class ApifyDMSender(DMSender):
    """Sends via Apify actor (gray area — use with caution)."""

    def __init__(self, apify_token: str):
        self.apify_token = apify_token

    def send_dm(self, handle: str, message: str) -> bool:
        raise NotImplementedError("Apify DM sender not yet implemented.")


# ---------------------------------------------------------------------------
# DM generation
# ---------------------------------------------------------------------------

def _load_system_prompt() -> str:
    if PROMPT_PATH.exists():
        return PROMPT_PATH.read_text(encoding="utf-8").strip()
    return (
        "Eres un asistente que genera mensajes directos de Instagram para negocios venezolanos "
        "de turismo y hospitalidad. El DM debe ser breve (máximo 300 caracteres), casual, "
        "en español venezolano (tuteo), con 1-2 emojis relevantes, personalizado y terminar "
        "con una pregunta para generar respuesta."
    )


def generate_dm(business: dict, config: dict) -> str:
    """Use Claude to generate a personalized IG DM for a business.

    Args:
        business: Dict with keys: name, ig_handle, ig_bio, region, city,
                  business_type, ig_content_profile, ig_avg_engagement_rate.
        config: App config dict.

    Returns:
        DM text string (≤300 chars).
    """
    import anthropic

    system_prompt = _load_system_prompt()

    content_snippet = ""
    profile = business.get("ig_content_profile") or {}
    if isinstance(profile, dict):
        posts = profile.get("posts") or []
        if posts:
            content_snippet = posts[0].get("caption_snippet") or ""
    themes = business.get("ig_content_themes") or []

    user_prompt = (
        f"Genera un DM de Instagram para este negocio venezolano de turismo:\n\n"
        f"Nombre: {business.get('name', '')}\n"
        f"Handle: @{business.get('ig_handle', '')}\n"
        f"Bio: {business.get('ig_bio', '') or 'No disponible'}\n"
        f"Tipo: {business.get('business_type', '') or business.get('category', '')}\n"
        f"Ciudad/Región: {business.get('city', '')} — {business.get('region', '')}\n"
        f"Seguidores: {business.get('ig_followers', 'desconocido')}\n"
        f"Último post (fragmento): {content_snippet or 'No disponible'}\n"
        f"Temas de contenido: {', '.join(themes) if themes else 'No disponible'}\n\n"
        f"El mensaje debe mencionar brevemente nuestra plataforma VeneZuela SuperApp "
        f"como socio fundador y terminar con una pregunta. Máximo 300 caracteres."
    )

    client = anthropic.Anthropic()
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=200,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return response.content[0].text.strip()


# ---------------------------------------------------------------------------
# DM Queue manager
# ---------------------------------------------------------------------------

class InstagramDMManager:
    """Manages the IG DM outreach queue."""

    MAX_PER_DAY = 20
    COOLDOWN_DAYS = 30

    def __init__(self, config: dict, sender: Optional[DMSender] = None):
        self.config = config
        dm_settings = config.get("instagram", {}).get("dm_settings", {})
        self.max_per_day = dm_settings.get("max_per_day", self.MAX_PER_DAY)
        self.cooldown_days = dm_settings.get("cooldown_days", self.COOLDOWN_DAYS)
        self.min_followers = dm_settings.get("min_followers_to_dm", 100)
        self.sender = sender or ManualDMSender()

    # ------------------------------------------------------------------
    # Eligibility
    # ------------------------------------------------------------------

    def _is_eligible(self, business, session) -> tuple[bool, str]:
        """Check if a business is eligible for a new DM."""
        from src.db.models import InstagramDMQueue

        if not business.ig_handle:
            return False, "no ig_handle"
        if (business.ig_followers or 0) < self.min_followers:
            return False, f"followers {business.ig_followers} < {self.min_followers}"

        cooldown_cutoff = datetime.now(tz=timezone.utc) - timedelta(days=self.cooldown_days)
        recent = (
            session.query(InstagramDMQueue)
            .filter(
                InstagramDMQueue.business_id == business.id,
                InstagramDMQueue.generated_at >= cooldown_cutoff,
            )
            .first()
        )
        if recent:
            return False, f"cooldown (last dm: {recent.generated_at.date()})"

        return True, "ok"

    def _count_sent_today(self, session) -> int:
        from src.db.models import InstagramDMQueue

        today_start = datetime.now(tz=timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        return (
            session.query(InstagramDMQueue)
            .filter(
                InstagramDMQueue.sent_at >= today_start,
                InstagramDMQueue.status.in_(["sent", "delivered", "responded"]),
            )
            .count()
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def queue_dms(
        self,
        session,
        tier: str = "A",
        region: Optional[str] = None,
        limit: int = 50,
    ) -> int:
        """Generate DMs for eligible businesses and add to the queue.

        Returns count of newly queued DMs.
        """
        from src.db.models import Business, BusinessTier, InstagramDMQueue

        query = session.query(Business).filter(
            Business.is_active == True,
            Business.ig_handle.isnot(None),
        )
        if tier != "all":
            tier_enum = BusinessTier(tier)
            query = query.filter(Business.tier == tier_enum)
        if region:
            query = query.filter(Business.region == region)

        query = query.order_by(Business.score.desc()).limit(limit * 3)  # over-fetch for filtering
        businesses = query.all()

        queued = 0
        for biz in businesses:
            if queued >= limit:
                break
            eligible, reason = self._is_eligible(biz, session)
            if not eligible:
                logger.debug("Skipping %s: %s", biz.ig_handle, reason)
                continue

            biz_dict = {
                "name": biz.name,
                "ig_handle": biz.ig_handle,
                "ig_bio": biz.ig_bio,
                "region": biz.region,
                "city": biz.city,
                "business_type": biz.business_type,
                "category": biz.category,
                "ig_followers": biz.ig_followers,
                "ig_content_profile": biz.ig_content_profile,
                "ig_content_themes": biz.ig_content_themes,
                "ig_avg_engagement_rate": biz.ig_avg_engagement_rate,
            }

            try:
                message_text = generate_dm(biz_dict, self.config)
            except Exception as exc:
                logger.error("DM generation failed for %s: %s", biz.ig_handle, exc)
                continue

            dm_entry = InstagramDMQueue(
                business_id=biz.id,
                ig_handle=biz.ig_handle,
                message_text=message_text,
                status="pending",
                send_method="manual",
            )
            session.add(dm_entry)
            queued += 1

        session.commit()
        return queued

    def show_queue(self, session, status: str = "pending") -> None:
        """Print a rich table of pending DMs."""
        from src.db.models import InstagramDMQueue, Business

        rows = (
            session.query(InstagramDMQueue, Business)
            .join(Business, InstagramDMQueue.business_id == Business.id)
            .filter(InstagramDMQueue.status == status)
            .order_by(InstagramDMQueue.generated_at.asc())
            .all()
        )

        table = Table(title=f"IG DM Queue — {status} ({len(rows)})")
        table.add_column("ID", style="dim", width=6)
        table.add_column("Handle", style="cyan")
        table.add_column("Business", style="bold")
        table.add_column("Message", style="white", max_width=60)
        table.add_column("Tier", style="yellow", width=5)
        table.add_column("Generated", style="dim")

        for dm, biz in rows:
            table.add_row(
                str(dm.id),
                f"@{dm.ig_handle}",
                biz.name[:35],
                dm.message_text[:80] + ("…" if len(dm.message_text) > 80 else ""),
                biz.tier.value if biz.tier else "—",
                dm.generated_at.strftime("%m/%d %H:%M") if dm.generated_at else "—",
            )

        console.print(table)

    def process_manual(self, session, business_id: str) -> bool:
        """Open IG profile and copy DM text to clipboard for manual sending."""
        from src.db.models import InstagramDMQueue

        dm = (
            session.query(InstagramDMQueue)
            .filter(
                InstagramDMQueue.business_id == business_id,
                InstagramDMQueue.status == "pending",
            )
            .order_by(InstagramDMQueue.generated_at.asc())
            .first()
        )
        if not dm:
            console.print(f"[yellow]No pending DM for business {business_id}[/]")
            return False

        console.print(f"\n[bold cyan]DM for @{dm.ig_handle}[/]")
        console.print(f"[dim]({len(dm.message_text)} chars)[/]")
        console.print(f"\n{dm.message_text}\n")

        success = self.sender.send_dm(dm.ig_handle, dm.message_text)
        if success:
            dm.status = "sent"
            dm.sent_at = datetime.utcnow()
            session.commit()
        return success

    def process_next(self, session) -> bool:
        """Process the next pending DM in the queue."""
        from src.db.models import InstagramDMQueue

        if self._count_sent_today(session) >= self.max_per_day:
            console.print(f"[yellow]Daily limit reached ({self.max_per_day} DMs/day)[/]")
            return False

        dm = (
            session.query(InstagramDMQueue)
            .filter(InstagramDMQueue.status == "pending")
            .order_by(InstagramDMQueue.generated_at.asc())
            .first()
        )
        if not dm:
            console.print("[yellow]No pending DMs in queue[/]")
            return False

        return self.process_manual(session, dm.business_id)

    def process_batch(self, session, limit: int = 20) -> int:
        """Process up to `limit` pending DMs with a pause between each."""
        import time

        processed = 0
        for _ in range(limit):
            if self._count_sent_today(session) >= self.max_per_day:
                console.print(f"[yellow]Daily limit reached.[/]")
                break
            success = self.process_next(session)
            if not success:
                break
            processed += 1
            if processed < limit:
                console.print("[dim]Waiting 5s before next DM…[/]")
                time.sleep(5)

        return processed

    def mark_sent(self, session, dm_id: int) -> None:
        from src.db.models import InstagramDMQueue

        dm = session.get(InstagramDMQueue, dm_id)
        if dm:
            dm.status = "sent"
            dm.sent_at = datetime.utcnow()
            session.commit()

    def mark_response(self, session, dm_id: int, response_text: str) -> str:
        """Record a response and classify intent."""
        from src.db.models import InstagramDMQueue
        from src.agents.classifier import classify_response

        dm = session.get(InstagramDMQueue, dm_id)
        if not dm:
            return "not_found"

        dm.response_text = response_text
        dm.responded_at = datetime.utcnow()
        dm.status = "responded"

        try:
            result = classify_response(response_text)
            dm.response_classification = result.get("intent", "unknown")
        except Exception:
            dm.response_classification = "unknown"

        session.commit()
        return dm.response_classification

    def dm_status(self, session) -> dict:
        """Return outreach stats dict."""
        from src.db.models import InstagramDMQueue
        from sqlalchemy import func

        rows = (
            session.query(InstagramDMQueue.status, func.count(InstagramDMQueue.id))
            .group_by(InstagramDMQueue.status)
            .all()
        )
        counts = {status: count for status, count in rows}
        total = sum(counts.values())
        responded = counts.get("responded", 0)
        sent = counts.get("sent", 0) + counts.get("delivered", 0) + responded
        conversion = round(responded / sent * 100, 1) if sent else 0.0

        return {
            "total": total,
            "pending": counts.get("pending", 0),
            "sent": sent,
            "delivered": counts.get("delivered", 0),
            "responded": responded,
            "failed": counts.get("failed", 0),
            "conversion_rate": conversion,
        }
