import os
import logging
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)

SYSTEM_PROMPT = (Path(__file__).parent.parent.parent / "config/prompts/composer_system.txt").read_text()


def compose_message(business: dict, touchpoint: str, channel: str) -> str:
    """Generate a personalized outreach message using Claude."""
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    user_prompt = f"""
Negocio: {business.get('name', 'Sin nombre')}
Ciudad: {business.get('city', '')}
Región: {business.get('region', '')}
Tipo: {business.get('business_type', '')}
Instagram: {business.get('ig_handle', 'No tiene')}
WhatsApp: {business.get('whatsapp_number', 'No registrado')}
Rating Google: {business.get('google_rating', 'N/A')} ({business.get('google_review_count', 0)} reseñas)
Punt. Pipeline: {business.get('score', 0)}/100 (Tier {business.get('tier', 'C')})

Canal: {channel}
Touchpoint: {touchpoint}

Redacta el mensaje ahora.
"""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=800,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return response.content[0].text.strip()
