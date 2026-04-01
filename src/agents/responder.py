import os
import logging
from pathlib import Path

import anthropic
import yaml
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)

SYSTEM_PROMPT = (Path(__file__).parent.parent.parent / "config/prompts/responder_system.txt").read_text()
KB_PATH = Path(__file__).parent.parent.parent / "config/prompts/qa_knowledge_base.yaml"


def load_knowledge_base() -> str:
    with open(KB_PATH) as f:
        kb = yaml.safe_load(f)
    sections = []
    for section, items in kb.items():
        sections.append(f"## {section}")
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    for k, v in item.items():
                        sections.append(f"**{k}**: {v}")
                else:
                    sections.append(f"- {item}")
        elif isinstance(items, dict):
            for k, v in items.items():
                sections.append(f"**{k}**: {v}")
    return "\n".join(sections)


KB_TEXT = load_knowledge_base()


def answer_question(question: str, business_context: dict = None) -> str:
    """Answer a question from the knowledge base using Claude."""
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    context_str = ""
    if business_context:
        context_str = f"\nContexto del negocio:\n- Nombre: {business_context.get('name', '')}\n- Ciudad: {business_context.get('city', '')}\n"

    user_msg = f"{context_str}\nBase de conocimiento:\n{KB_TEXT}\n\nPregunta del aliado:\n{question}"

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=600,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
    )
    return response.content[0].text.strip()
