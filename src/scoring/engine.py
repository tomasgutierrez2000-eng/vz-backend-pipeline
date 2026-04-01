from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session

from src.db.models import Business, BusinessTier


def evaluate_signal(business: Business, signal: dict) -> int:
    field = signal.get("field")
    condition = signal.get("condition")
    value = signal.get("value")
    points = signal.get("points", 0)

    raw = getattr(business, field, None)

    if condition == "equals":
        return points if raw == value else 0
    elif condition == "not_null":
        return points if raw is not None else 0
    elif condition == "gte":
        return points if (raw is not None and raw >= value) else 0
    elif condition == "newer_than_days":
        if raw is None:
            return 0
        cutoff = datetime.utcnow() - timedelta(days=value)
        return points if raw >= cutoff else 0
    elif condition == "in_list":
        return points if raw in (value or []) else 0
    elif condition == "any_true":
        alt_field = signal.get("alt_field")
        alt_raw = getattr(business, alt_field, None) if alt_field else None
        return points if (raw or alt_raw) else 0
    return 0


def score_business(business: Business, signals: list[dict]) -> tuple[int, dict]:
    breakdown = {}
    total = 0
    for signal in signals:
        pts = evaluate_signal(business, signal)
        breakdown[signal["name"]] = pts
        total += pts
    return min(total, 100), breakdown


def assign_tier(score: int, tiers: dict) -> BusinessTier:
    for tier_name, bounds in tiers.items():
        if bounds["min"] <= score <= bounds["max"]:
            return BusinessTier(tier_name)
    return BusinessTier.C


def run_scoring(config: dict, session: Session, limit: Optional[int] = None) -> dict:
    signals = config["scoring"]["signals"]
    tiers = config["scoring"]["tiers"]

    query = session.query(Business).filter(Business.is_active == True)
    if limit:
        query = query.limit(limit)
    businesses = query.all()

    updated = 0
    for biz in businesses:
        score, breakdown = score_business(biz, signals)
        tier = assign_tier(score, tiers)
        biz.score = score
        biz.tier = tier
        biz.score_breakdown = breakdown
        biz.scored_at = datetime.utcnow()
        updated += 1

    session.commit()
    return {"scored": updated}
