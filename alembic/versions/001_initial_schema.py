"""Initial schema

Revision ID: 001
Revises:
Create Date: 2026-03-31 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == 'postgresql':
        business_type_enum = sa.Enum('accommodation', 'experience', 'restaurant', 'transfer', 'other', name='businesstype')
        business_type_enum.create(bind)
        source_enum = sa.Enum('google_maps', 'tripadvisor', 'booking', 'instagram', 'manual', name='datasource')
        source_enum.create(bind)

    op.create_table(
        'businesses',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('normalized_name', sa.String(255), nullable=True),
        sa.Column('business_type', sa.String(50), nullable=True),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('city', sa.String(100), nullable=True),
        sa.Column('state', sa.String(100), nullable=True),
        sa.Column('region', sa.String(100), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('phone_primary', sa.String(30), nullable=True),
        sa.Column('phone_secondary', sa.String(30), nullable=True),
        sa.Column('whatsapp', sa.String(30), nullable=True),
        sa.Column('whatsapp_verified', sa.Boolean(), default=False),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('website', sa.String(500), nullable=True),
        sa.Column('instagram_handle', sa.String(100), nullable=True),
        sa.Column('ig_followers', sa.Integer(), nullable=True),
        sa.Column('ig_following', sa.Integer(), nullable=True),
        sa.Column('ig_post_count', sa.Integer(), nullable=True),
        sa.Column('ig_last_post_at', sa.DateTime(), nullable=True),
        sa.Column('ig_bio', sa.Text(), nullable=True),
        sa.Column('google_place_id', sa.String(255), nullable=True, unique=True),
        sa.Column('google_rating', sa.Float(), nullable=True),
        sa.Column('google_review_count', sa.Integer(), nullable=True),
        sa.Column('google_maps_url', sa.String(500), nullable=True),
        sa.Column('tripadvisor_url', sa.String(500), nullable=True),
        sa.Column('tripadvisor_rating', sa.Float(), nullable=True),
        sa.Column('tripadvisor_review_count', sa.Integer(), nullable=True),
        sa.Column('booking_url', sa.String(500), nullable=True),
        sa.Column('booking_rating', sa.Float(), nullable=True),
        sa.Column('source_google_maps', sa.Boolean(), default=False),
        sa.Column('source_tripadvisor', sa.Boolean(), default=False),
        sa.Column('source_bookingcom', sa.Boolean(), default=False),
        sa.Column('source_instagram', sa.Boolean(), default=False),
        sa.Column('lead_score', sa.Integer(), default=0),
        sa.Column('lead_tier', sa.String(1), nullable=True),
        sa.Column('score_breakdown', sa.JSON(), nullable=True),
        sa.Column('dedupe_key', sa.String(500), nullable=True),
        sa.Column('merged_into_id', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_businesses_region', 'businesses', ['region'])
    op.create_index('ix_businesses_lead_tier', 'businesses', ['lead_tier'])
    op.create_index('ix_businesses_business_type', 'businesses', ['business_type'])
    op.create_index('ix_businesses_dedupe_key', 'businesses', ['dedupe_key'])

    op.create_table(
        'scrape_runs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('source', sa.String(50), nullable=False),
        sa.Column('region', sa.String(100), nullable=True),
        sa.Column('actor_id', sa.String(200), nullable=True),
        sa.Column('apify_run_id', sa.String(200), nullable=True),
        sa.Column('status', sa.String(50), default='pending'),
        sa.Column('queries_count', sa.Integer(), default=0),
        sa.Column('records_fetched', sa.Integer(), default=0),
        sa.Column('records_normalized', sa.Integer(), default=0),
        sa.Column('records_inserted', sa.Integer(), default=0),
        sa.Column('records_duplicates', sa.Integer(), default=0),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'raw_scrape_results',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('scrape_run_id', sa.Integer(), sa.ForeignKey('scrape_runs.id'), nullable=False),
        sa.Column('source', sa.String(50), nullable=False),
        sa.Column('raw_data', sa.JSON(), nullable=False),
        sa.Column('normalized', sa.Boolean(), default=False),
        sa.Column('business_id', sa.Integer(), sa.ForeignKey('businesses.id'), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_raw_scrape_results_run_id', 'raw_scrape_results', ['scrape_run_id'])

    op.create_table(
        'review_queue',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('business_id_a', sa.Integer(), sa.ForeignKey('businesses.id'), nullable=False),
        sa.Column('business_id_b', sa.Integer(), sa.ForeignKey('businesses.id'), nullable=False),
        sa.Column('match_reason', sa.String(100), nullable=True),
        sa.Column('similarity_score', sa.Float(), nullable=True),
        sa.Column('status', sa.String(50), default='pending'),
        sa.Column('reviewed_by', sa.String(100), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        sa.Column('decision', sa.String(50), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'outreach_sequences',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('business_id', sa.Integer(), sa.ForeignKey('businesses.id'), nullable=False),
        sa.Column('sequence_name', sa.String(100), default='founding_partner_v1'),
        sa.Column('status', sa.String(50), default='active'),
        sa.Column('current_step', sa.Integer(), default=0),
        sa.Column('next_send_at', sa.DateTime(), nullable=True),
        sa.Column('last_response_at', sa.DateTime(), nullable=True),
        sa.Column('response_classification', sa.String(50), nullable=True),
        sa.Column('paused_reason', sa.String(200), nullable=True),
        sa.Column('started_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_outreach_sequences_business_id', 'outreach_sequences', ['business_id'])
    op.create_index('ix_outreach_sequences_status', 'outreach_sequences', ['status'])
    op.create_index('ix_outreach_sequences_next_send_at', 'outreach_sequences', ['next_send_at'])

    op.create_table(
        'outreach_interactions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sequence_id', sa.Integer(), sa.ForeignKey('outreach_sequences.id'), nullable=False),
        sa.Column('business_id', sa.Integer(), sa.ForeignKey('businesses.id'), nullable=False),
        sa.Column('direction', sa.String(10), nullable=False),
        sa.Column('channel', sa.String(50), nullable=False),
        sa.Column('touchpoint', sa.String(100), nullable=True),
        sa.Column('message_content', sa.Text(), nullable=True),
        sa.Column('classification', sa.String(50), nullable=True),
        sa.Column('classification_confidence', sa.Float(), nullable=True),
        sa.Column('external_message_id', sa.String(200), nullable=True),
        sa.Column('sent_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'intake_pipeline',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('business_id', sa.Integer(), sa.ForeignKey('businesses.id'), nullable=False, unique=True),
        sa.Column('stage', sa.String(100), default='interest_confirmed'),
        sa.Column('stage_entered_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('call_scheduled_at', sa.DateTime(), nullable=True),
        sa.Column('call_completed_at', sa.DateTime(), nullable=True),
        sa.Column('listing_draft_id', sa.Integer(), nullable=True),
        sa.Column('listing_approved_at', sa.DateTime(), nullable=True),
        sa.Column('went_live_at', sa.DateTime(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('blocker', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'listing_drafts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('business_id', sa.Integer(), sa.ForeignKey('businesses.id'), nullable=False),
        sa.Column('title_en', sa.String(500), nullable=True),
        sa.Column('title_es', sa.String(500), nullable=True),
        sa.Column('description_en', sa.Text(), nullable=True),
        sa.Column('description_es', sa.Text(), nullable=True),
        sa.Column('category_tags', sa.JSON(), nullable=True),
        sa.Column('amenities', sa.JSON(), nullable=True),
        sa.Column('suggested_price_usd', sa.Float(), nullable=True),
        sa.Column('status', sa.String(50), default='draft'),
        sa.Column('approved_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('listing_drafts')
    op.drop_table('intake_pipeline')
    op.drop_table('outreach_interactions')
    op.drop_table('outreach_sequences')
    op.drop_table('review_queue')
    op.drop_table('raw_scrape_results')
    op.drop_table('scrape_runs')
    op.drop_table('businesses')
