import logging
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

from src.db.connection import get_session
from src.db.models import Business

log = logging.getLogger(__name__)
app = FastAPI(title="VZ Pipeline Webhook Server")


@app.post("/webhook/respondio")
async def respondio_webhook(request: Request):
    """Handle inbound messages from Respond.io."""
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    phone = payload.get("contact", {}).get("phone")
    message = payload.get("message", {}).get("text", "")
    channel = payload.get("channel", "whatsapp")

    if not phone or not message:
        return JSONResponse({"status": "ignored", "reason": "missing phone or message"})

    with get_session() as session:
        biz = session.query(Business).filter_by(phone_e164=phone).first()
        if not biz:
            return JSONResponse({"status": "ignored", "reason": "business not found"})

        from src.agents.orchestrator import OutreachOrchestrator
        import yaml, os
        config_path = os.path.join(os.path.dirname(__file__), "../../config/config.yaml")
        with open(config_path) as f:
            config = yaml.safe_load(f)
        orch = OutreachOrchestrator(config)
        result = orch.handle_inbound(biz, message, channel, session)

    return JSONResponse({"status": "processed", "intent": result["intent"], "reply": result.get("reply")})


@app.post("/webhook/instantly")
async def instantly_webhook(request: Request):
    """Handle email replies from Instantly.ai."""
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    email = payload.get("from_email", "")
    message = payload.get("body_text", "")

    if not email or not message:
        return JSONResponse({"status": "ignored"})

    with get_session() as session:
        biz = session.query(Business).filter_by(email=email).first()
        if not biz:
            return JSONResponse({"status": "ignored", "reason": "business not found"})

        from src.agents.classifier import classify_response
        result = classify_response(message)

    return JSONResponse({"status": "processed", "intent": result.get("intent")})


@app.get("/health")
async def health():
    return {"status": "ok"}
