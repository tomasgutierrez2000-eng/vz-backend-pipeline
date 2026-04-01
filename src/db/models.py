import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean, Column, DateTime, Enum, Float, ForeignKey,
    Index, Integer, String, Text, JSON, UniqueConstraint
)
from sqlalchemy.orm import DeclarativeBase, relationship


def gen_uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class BusinessTier(str, enum.Enum):
    A = "A"
    B = "B"
    C = "C"


class OutreachStatus(str, enum.Enum):
    pending = "pending"
    active = "active"
    paused = "paused"
    responded = "responded"
    opted_out = "opted_out"
    converted = "converted"
    closed = "closed"


class ReviewStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    merged = "merged"


class IntakeStage(str, enum.Enum):
    lead = "lead"
    interested = "interested"
    docs_requested = "docs_requested"
    docs_received = "docs_received"
    contract_sent = "contract_sent"
    contract_signed = "contract_signed"
    onboarding = "onboarding"
    live = "live"


class Business(Base):
    __tablename__ = "businesses"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Identity
    name = Column(String(255), nullable=False)
    name_normalized = Column(String(255), index=True)
    dedupe_key = Column(String(64), unique=True, index=True)

    # Business type
    business_type = Column(String(50), index=True)
    category = Column(String(100))

    # Location
    region = Column(String(50), index=True)
    city = Column(String(100), index=True)
    state = Column(String(100))
    address = Column(Text)
    address_normalized = Column(Text)
    latitude = Column(Float)
    longitude = Column(Float)
    country = Column(String(2), default="VE")

    # Contact
    phone_raw = Column(String(50))
    phone_e164 = Column(String(20), index=True)
    phone_local = Column(String(20))
    whatsapp_number = Column(String(20))
    whatsapp_verified = Column(Boolean, default=False)
    email = Column(String(255), index=True)
    website = Column(String(500))

    # Social
    ig_handle = Column(String(100), index=True)
    ig_profile_url = Column(String(500))
    ig_followers = Column(Integer)
    ig_following = Column(Integer)
    ig_post_count = Column(Integer)
    ig_bio = Column(Text)
    ig_last_post_at = Column(DateTime)
    ig_verified = Column(Boolean, default=False)

    # Google Maps
    google_place_id = Column(String(100), unique=True, index=True)
    google_maps_url = Column(String(500))
    google_rating = Column(Float)
    google_review_count = Column(Integer)

    # TripAdvisor
    tripadvisor_id = Column(String(100))
    tripadvisor_url = Column(String(500))
    tripadvisor_rating = Column(Float)
    tripadvisor_review_count = Column(Integer)

    # Booking.com
    booking_id = Column(String(100))
    booking_url = Column(String(500))
    booking_rating = Column(Float)
    booking_review_count = Column(Integer)

    # Source flags
    source_google = Column(Boolean, default=False)
    source_tripadvisor = Column(Boolean, default=False)
    source_bookingcom = Column(Boolean, default=False)
    source_instagram = Column(Boolean, default=False)

    # Instagram content profile (post history analysis)
    ig_content_profile = Column(JSON, nullable=True)
    ig_avg_engagement_rate = Column(Float, nullable=True)
    ig_posting_frequency = Column(Float, nullable=True)  # posts per week
    ig_content_themes = Column(JSON, nullable=True)  # list of theme strings
    ig_discovered_via = Column(String(50), nullable=True)  # 'hashtag', 'location', 'competitor_follower', 'google_maps'

    # Scoring
    score = Column(Integer, default=0)
    tier = Column(Enum(BusinessTier))
    score_breakdown = Column(JSON)
    scored_at = Column(DateTime)

    # Outreach state
    outreach_status = Column(Enum(OutreachStatus), default=OutreachStatus.pending)
    outreach_sequence_name = Column(String(100))
    outreach_current_step = Column(Integer, default=0)
    outreach_next_at = Column(DateTime)
    opted_out_at = Column(DateTime)
    opted_out_reason = Column(String(255))

    # Intake
    intake_stage = Column(Enum(IntakeStage))
    assigned_to = Column(String(100))
    notes = Column(Text)

    # Meta
    is_active = Column(Boolean, default=True)
    manually_reviewed = Column(Boolean, default=False)
    raw_data = Column(JSON)

    __table_args__ = (
        Index("ix_businesses_region_tier", "region", "tier"),
        Index("ix_businesses_score", "score"),
    )

    raw_results = relationship("RawScrapeResult", back_populates="business")
    outreach_sequences = relationship("OutreachSequence", back_populates="business")
    intake_pipeline = relationship("IntakePipeline", back_populates="business", uselist=False)
    listing_drafts = relationship("ListingDraft", back_populates="business")


class RawScrapeResult(Base):
    __tablename__ = "raw_scrape_results"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    scrape_run_id = Column(String(36), ForeignKey("scrape_runs.id"), nullable=False)
    business_id = Column(String(36), ForeignKey("businesses.id"))
    source = Column(String(50), nullable=False)
    raw_json = Column(JSON, nullable=False)
    normalized_json = Column(JSON)
    status = Column(String(20), default="raw")
    error = Column(Text)

    business = relationship("Business", back_populates="raw_results")
    scrape_run = relationship("ScrapeRun", back_populates="raw_results")


class ScrapeRun(Base):
    __tablename__ = "scrape_runs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime)
    actor_name = Column(String(100), nullable=False)
    apify_run_id = Column(String(100))
    region = Column(String(50))
    city = Column(String(100))
    business_type = Column(String(50))
    status = Column(String(20), default="running")
    records_found = Column(Integer, default=0)
    records_inserted = Column(Integer, default=0)
    records_merged = Column(Integer, default=0)
    error = Column(Text)

    raw_results = relationship("RawScrapeResult", back_populates="scrape_run")


class ReviewQueue(Base):
    __tablename__ = "review_queue"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    reviewed_at = Column(DateTime)
    business_id_a = Column(String(36), ForeignKey("businesses.id"), nullable=False)
    business_id_b = Column(String(36), ForeignKey("businesses.id"), nullable=False)
    reason = Column(String(100))
    similarity_score = Column(Float)
    status = Column(Enum(ReviewStatus), default=ReviewStatus.pending)
    reviewer = Column(String(100))
    resolution = Column(String(255))


class OutreachSequence(Base):
    __tablename__ = "outreach_sequences"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    business_id = Column(String(36), ForeignKey("businesses.id"), nullable=False)
    sequence_name = Column(String(100), nullable=False)
    current_step = Column(Integer, default=0)
    status = Column(Enum(OutreachStatus), default=OutreachStatus.active)
    started_at = Column(DateTime, default=datetime.utcnow)
    next_send_at = Column(DateTime)
    paused_at = Column(DateTime)
    completed_at = Column(DateTime)

    business = relationship("Business", back_populates="outreach_sequences")
    interactions = relationship("OutreachInteraction", back_populates="sequence")


class OutreachInteraction(Base):
    __tablename__ = "outreach_interactions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    sequence_id = Column(String(36), ForeignKey("outreach_sequences.id"), nullable=False)
    business_id = Column(String(36), ForeignKey("businesses.id"), nullable=False)
    direction = Column(String(10), nullable=False)  # inbound / outbound
    channel = Column(String(30), nullable=False)
    touchpoint = Column(String(50))
    message_body = Column(Text)
    intent = Column(String(50))
    intent_confidence = Column(Float)
    responded_at = Column(DateTime)
    external_id = Column(String(200))
    metadata_ = Column("metadata", JSON)

    sequence = relationship("OutreachSequence", back_populates="interactions")


class IntakePipeline(Base):
    __tablename__ = "intake_pipeline"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    business_id = Column(String(36), ForeignKey("businesses.id"), nullable=False, unique=True)
    stage = Column(Enum(IntakeStage), default=IntakeStage.lead, nullable=False)
    assigned_to = Column(String(100))
    contract_url = Column(String(500))
    docs_received = Column(JSON)
    notes = Column(Text)
    stage_history = Column(JSON, default=list)

    business = relationship("Business", back_populates="intake_pipeline")


class ListingDraft(Base):
    __tablename__ = "listing_drafts"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    business_id = Column(String(36), ForeignKey("businesses.id"), nullable=False)
    title = Column(String(255))
    description = Column(Text)
    highlights = Column(JSON)
    amenities = Column(JSON)
    price_range = Column(String(50))
    photos = Column(JSON)
    status = Column(String(20), default="draft")
    published_at = Column(DateTime)
    draft_json = Column(JSON)

    business = relationship("Business", back_populates="listing_drafts")


class InstagramDMQueue(Base):
    __tablename__ = "instagram_dm_queue"

    id = Column(Integer, primary_key=True, autoincrement=True)
    business_id = Column(String(36), ForeignKey("businesses.id"), nullable=False)
    ig_handle = Column(String(100), nullable=False)
    message_text = Column(Text, nullable=False)
    status = Column(String(20), default="pending")  # pending, sent, delivered, responded, failed
    generated_at = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime, nullable=True)
    responded_at = Column(DateTime, nullable=True)
    response_text = Column(Text, nullable=True)
    response_classification = Column(String(50), nullable=True)
    send_method = Column(String(20), default="manual")  # manual, meta_api, apify
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    business = relationship("Business", foreign_keys=[business_id])
