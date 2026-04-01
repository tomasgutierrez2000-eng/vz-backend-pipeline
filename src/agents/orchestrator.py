import logging
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from src.db.models import Business, OutreachSequence, OutreachInteraction, OutreachStatus
from src.agents.composer import compose_message
from src.agents.classifier import classify_response

log = logging.getLogger(__name__)


class OutreachOrchestrator:
    def __init__(self, config: dict):
        self.config = config
        self.sequence_config = config.get("outreach_sequence", {})
        self.steps = self.sequence_config.get("steps", [])

    def start_sequence(self, business: Business, session: Session) -> OutreachSequence:
        seq = OutreachSequence(
            business_id=business.id,
            sequence_name=self.sequence_config.get("name", "founding_partner_v1"),
            current_step=0,
            status=OutreachStatus.active,
            next_send_at=datetime.utcnow(),
        )
        session.add(seq)
        session.flush()
        return seq

    def advance_sequence(self, seq: OutreachSequence, business: Business, session: Session) -> bool:
        """Execute the next due step. Returns True if message was sent."""
        if seq.status != OutreachStatus.active:
            return False
        if seq.next_send_at and datetime.utcnow() < seq.next_send_at:
            return False
        if seq.current_step >= len(self.steps):
            seq.status = OutreachStatus.closed
            seq.completed_at = datetime.utcnow()
            session.commit()
            return False

        step = self.steps[seq.current_step]
        biz_dict = {
            "name": business.name,
            "city": business.city,
            "region": business.region,
            "business_type": business.business_type,
            "ig_handle": business.ig_handle,
            "whatsapp_number": business.whatsapp_number,
            "google_rating": business.google_rating,
            "google_review_count": business.google_review_count,
            "score": business.score,
            "tier": business.tier.value if business.tier else "C",
        }

        try:
            message = compose_message(biz_dict, step["touchpoint"], step["channel"])
        except Exception as e:
            log.error(f"Compose failed for {business.id}: {e}")
            return False

        interaction = OutreachInteraction(
            sequence_id=seq.id,
            business_id=business.id,
            direction="outbound",
            channel=step["channel"],
            touchpoint=step["touchpoint"],
            message_body=message,
        )
        session.add(interaction)

        seq.current_step += 1
        next_step_offset = self.steps[seq.current_step]["day_offset"] if seq.current_step < len(self.steps) else 999
        seq.next_send_at = datetime.utcnow() + timedelta(days=next_step_offset - step["day_offset"])
        session.commit()
        return True

    def handle_inbound(self, business: Business, message: str,
                       channel: str, session: Session) -> dict:
        """Process an inbound message, classify it, update state."""
        from src.agents.responder import answer_question

        classification = classify_response(message)
        intent = classification.get("intent", "question")

        # Find active sequence
        seq = session.query(OutreachSequence).filter_by(
            business_id=business.id, status=OutreachStatus.active
        ).first()

        interaction = OutreachInteraction(
            sequence_id=seq.id if seq else None,
            business_id=business.id,
            direction="inbound",
            channel=channel,
            message_body=message,
            intent=intent,
            intent_confidence=classification.get("confidence"),
            responded_at=datetime.utcnow(),
        )
        session.add(interaction)

        reply = None
        if intent == "opt_out":
            if seq:
                seq.status = OutreachStatus.opted_out
            business.outreach_status = OutreachStatus.opted_out
            business.opted_out_at = datetime.utcnow()
        elif intent == "converted":
            if seq:
                seq.status = OutreachStatus.converted
            business.outreach_status = OutreachStatus.converted
        elif intent == "question":
            biz_ctx = {"name": business.name, "city": business.city}
            reply = answer_question(message, biz_ctx)
        elif intent == "interested":
            if seq:
                seq.status = OutreachStatus.responded
            biz_ctx = {"name": business.name, "city": business.city}
            reply = answer_question(message, biz_ctx)

        session.commit()
        return {"intent": intent, "reply": reply, "classification": classification}

    def run_pending(self, session: Session) -> dict:
        """Process all sequences with pending sends."""
        sent = 0
        sequences = session.query(OutreachSequence).filter(
            OutreachSequence.status == OutreachStatus.active,
            OutreachSequence.next_send_at <= datetime.utcnow(),
        ).all()

        for seq in sequences:
            biz = session.get(Business, seq.business_id)
            if biz and self.advance_sequence(seq, biz, session):
                sent += 1

        return {"processed": len(sequences), "sent": sent}
