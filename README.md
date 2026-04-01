# vz-backend-pipeline

Venezuela Tourism SuperApp — Backend Pipeline (Phase 1 + 2)

A Python CLI tool for scraping, normalizing, deduplicating, enriching, scoring, and outreaching to Venezuelan hospitality businesses.

## Overview

This pipeline discovers Venezuelan hotels, posadas, tour operators, and restaurants via:
- **Google Maps** — primary source with ratings, reviews, coordinates
- **TripAdvisor** — additional ratings and reviews
- **Booking.com** — accommodation listings
- **Instagram** — hashtag-based discovery of local businesses

It then enriches, scores, and initiates AI-powered outreach via WhatsApp and email.

## Setup

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -e .
cp .env.example .env  # fill in your API keys
```

## Database

Supports both PostgreSQL (production) and SQLite (development):

```bash
# SQLite (no setup needed)
DATABASE_URL=sqlite:///./vz_pipeline.db

# PostgreSQL
DATABASE_URL=postgresql://localhost:5432/vz_pipeline
alembic upgrade head
```

## CLI Commands

### Scraping
```bash
superapp scrape run --source google_maps --region losroques
superapp scrape run --source google_maps --all
superapp scrape status
```

### Normalization & Dedup
```bash
superapp normalize --source google_maps
superapp dedup run
superapp dedup review  # interactive review of uncertain matches
```

### Enrichment
```bash
superapp enrich run --type whatsapp
superapp enrich run --all
superapp enrich stats
```

### Scoring
```bash
superapp score run
superapp score run --region merida
superapp score distribution
superapp score explain --business-id 42
```

### Outreach (AI Agents)
```bash
superapp compose --tier A --region losroques
superapp compose --business-id 42
superapp classify --message "Hola, me interesa saber más" --business-id 42
superapp respond --business-id 42 --message "¿Cuánto cobran de comisión?"
superapp sequence start --tier A --region losroques
superapp sequence run   # run via cron
superapp sequence status
```

### Listing Builder
```bash
superapp listing draft --business-id 42
```

### Intake Pipeline
```bash
superapp intake status
superapp intake advance --business-id 42 --stage call_scheduled
```

## Architecture

```
Scraping → Normalize → Dedup → Enrich → Score → Compose → Sequence → Intake
```

## Priority Regions

1. Los Roques
2. Isla de Margarita
3. Canaima & Gran Sabana
4. Mérida & Los Andes
5. Caracas
6. Choroní & Henri Pittier
7. Morrocoy
