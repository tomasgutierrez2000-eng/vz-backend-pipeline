import logging
from datetime import datetime
from sqlalchemy.orm import Session

from src.db.models import Business, IntakePipeline, IntakeStage

log = logging.getLogger(__name__)

STAGE_ORDER = [
    IntakeStage.lead,
    IntakeStage.interested,
    IntakeStage.docs_requested,
    IntakeStage.docs_received,
    IntakeStage.contract_sent,
    IntakeStage.contract_signed,
    IntakeStage.onboarding,
    IntakeStage.live,
]


def get_or_create_intake(business: Business, session: Session) -> IntakePipeline:
    intake = session.query(IntakePipeline).filter_by(business_id=business.id).first()
    if not intake:
        intake = IntakePipeline(business_id=business.id, stage=IntakeStage.lead)
        session.add(intake)
        session.flush()
    return intake


def advance_stage(business_id: str, session: Session, notes: str = "") -> dict:
    intake = session.query(IntakePipeline).filter_by(business_id=business_id).first()
    if not intake:
        return {"error": "Intake record not found"}

    current_idx = STAGE_ORDER.index(intake.stage) if intake.stage in STAGE_ORDER else 0
    if current_idx >= len(STAGE_ORDER) - 1:
        return {"status": "already_at_final_stage", "stage": intake.stage.value}

    old_stage = intake.stage.value
    new_stage = STAGE_ORDER[current_idx + 1]
    intake.stage = new_stage
    intake.updated_at = datetime.utcnow()

    history = intake.stage_history or []
    history.append({"from": old_stage, "to": new_stage.value, "at": datetime.utcnow().isoformat(), "notes": notes})
    intake.stage_history = history

    if notes:
        intake.notes = notes

    session.commit()
    return {"status": "advanced", "from": old_stage, "to": new_stage.value}


def get_pipeline_summary(session: Session) -> dict:
    summary = {}
    for stage in STAGE_ORDER:
        count = session.query(IntakePipeline).filter_by(stage=stage).count()
        summary[stage.value] = count
    return summary
