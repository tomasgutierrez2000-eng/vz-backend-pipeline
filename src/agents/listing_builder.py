import os
import json
import logging
from pathlib import Path
from datetime import datetime

import anthropic
from dotenv import load_dotenv
from sqlalchemy.orm import Session

from src.db.models import Business, ListingDraft

load_dotenv()
log = logging.getLogger(__name__)

SYSTEM_PROMPT = (Path(__file__).parent.parent.parent / "config/prompts/listing_builder_system.txt").read_text()


def build_listing(business: Business, session: Session) -> ListingDraft:
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    user_msg = f"""
Nombre: {business.name}
Tipo: {business.business_type}
Ciudad: {business.city}, {business.state}
Región: {business.region}
Rating Google: {business.google_rating} ({business.google_review_count} reseñas)
Rating TripAdvisor: {business.tripadvisor_rating}
Rating Booking: {business.booking_rating}
Seguidores IG: {business.ig_followers}
Bio IG: {business.ig_bio}
Website: {business.website}

Genera el listing ahora en JSON.
"""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
    )
    raw = response.content[0].text.strip()

    try:
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        draft_data = json.loads(raw)
    except json.JSONDecodeError:
        draft_data = {"raw_text": raw}

    draft = ListingDraft(
        business_id=business.id,
        title=draft_data.get("title", business.name),
        description=draft_data.get("description"),
        highlights=draft_data.get("highlights"),
        amenities=draft_data.get("amenities"),
        price_range=draft_data.get("price_range"),
        draft_json=draft_data,
        status="draft",
    )
    session.add(draft)
    session.commit()
    return draft
