import math
from typing import Optional

from Levenshtein import ratio as lev_ratio
from sqlalchemy.orm import Session

from src.db.models import Business, ReviewQueue


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


def deduplicate(record: dict, session: Session) -> tuple[Optional[str], str]:
    """
    Returns (existing_business_id_or_None, action) where action is:
    'insert', 'merge', 'review'
    """
    # Tier 1: exact Google place ID
    if record.get("google_place_id"):
        existing = session.query(Business).filter_by(
            google_place_id=record["google_place_id"]
        ).first()
        if existing:
            return existing.id, "merge"

    # Tier 2: exact dedupe_key
    if record.get("dedupe_key"):
        existing = session.query(Business).filter_by(
            dedupe_key=record["dedupe_key"]
        ).first()
        if existing:
            return existing.id, "merge"

    # Tier 3: phone match
    if record.get("phone_e164"):
        existing = session.query(Business).filter_by(
            phone_e164=record["phone_e164"]
        ).first()
        if existing:
            return existing.id, "merge"

    # Tier 4: fuzzy name + proximity
    if record.get("latitude") and record.get("longitude") and record.get("name_normalized"):
        candidates = session.query(Business).filter(
            Business.city == record.get("city"),
            Business.name_normalized.isnot(None),
        ).limit(200).all()
        for candidate in candidates:
            if not candidate.latitude or not candidate.longitude:
                continue
            dist = haversine_km(
                record["latitude"], record["longitude"],
                candidate.latitude, candidate.longitude
            )
            if dist > 0.5:
                continue
            name_sim = lev_ratio(record["name_normalized"], candidate.name_normalized)
            if name_sim > 0.90:
                return candidate.id, "merge"
            if name_sim > 0.75:
                # Queue for manual review
                rq = ReviewQueue(
                    business_id_a=candidate.id,
                    business_id_b="__pending__",
                    reason="fuzzy_name_proximity",
                    similarity_score=name_sim,
                )
                session.add(rq)
                return None, "review"

    return None, "insert"


def merge_fields(existing: Business, record: dict) -> None:
    """Best-field merge: prefer non-null incoming values, take higher counts."""
    scalar_fields = [
        "address", "city", "state", "latitude", "longitude",
        "phone_raw", "phone_e164", "whatsapp_number", "email", "website",
        "ig_handle", "ig_profile_url", "ig_followers", "ig_post_count", "ig_bio",
        "google_maps_url", "tripadvisor_url", "booking_url",
        "tripadvisor_id", "booking_id",
        "category", "business_type",
    ]
    for field in scalar_fields:
        if record.get(field) and not getattr(existing, field, None):
            setattr(existing, field, record[field])

    # Take higher counts
    for count_field in ["google_review_count", "tripadvisor_review_count", "booking_review_count", "ig_followers"]:
        existing_val = getattr(existing, count_field, None) or 0
        new_val = record.get(count_field) or 0
        if new_val > existing_val:
            setattr(existing, count_field, new_val)

    # Take higher ratings (assume more reviews = more accurate)
    for rating_field in ["google_rating", "tripadvisor_rating", "booking_rating"]:
        existing_val = getattr(existing, rating_field, None)
        new_val = record.get(rating_field)
        if new_val and not existing_val:
            setattr(existing, rating_field, new_val)

    # Source flags: OR them
    for flag in ["source_google", "source_tripadvisor", "source_bookingcom", "source_instagram"]:
        if record.get(flag):
            setattr(existing, flag, True)
