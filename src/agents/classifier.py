import os
import json
import logging
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)

SYSTEM_PROMPT = (Path(__file__).parent.parent.parent / "config/prompts/classifier_system.txt").read_text()

INTENTS = [
    "interested",       # Quiere saber más / está abierto
    "not_interested",   # Rechazo claro
    "question",         # Tiene preguntas
    "opt_out",          # Pide no ser contactado
    "converted",        # Aceptó registrarse / firmó
]


def classify_response(message: str) -> dict:
    """Classify an inbound message. Returns {intent, confidence, summary}."""
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=256,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": message}],
    )

    raw = response.content[0].text.strip()
    try:
        result = json.loads(raw)
        if result.get("intent") not in INTENTS:
            result["intent"] = "question"
        return result
    except json.JSONDecodeError:
        log.warning(f"Classifier returned non-JSON: {raw}")
        return {"intent": "question", "confidence": 0.5, "summary": raw[:200]}
