import pytest
from unittest.mock import MagicMock, patch
from src.scraping.dedup import haversine_km, merge_fields
from src.db.models import Business


def test_haversine_same_point():
    assert haversine_km(10.5, -66.9, 10.5, -66.9) == pytest.approx(0.0)


def test_haversine_known_distance():
    # Caracas to Maracay ~ 100km
    dist = haversine_km(10.49, -66.87, 10.24, -67.60)
    assert 80 < dist < 120


def test_merge_fields_fills_missing():
    existing = Business(name="Posada A", city=None, email=None, google_review_count=5)
    record = {"city": "Caracas", "email": "info@posada.com", "google_review_count": 3}
    merge_fields(existing, record)
    assert existing.city == "Caracas"
    assert existing.email == "info@posada.com"
    assert existing.google_review_count == 5  # keeps higher


def test_merge_fields_takes_higher_count():
    existing = Business(name="Hotel B", google_review_count=10, ig_followers=500)
    record = {"google_review_count": 25, "ig_followers": 300}
    merge_fields(existing, record)
    assert existing.google_review_count == 25
    assert existing.ig_followers == 500


def test_merge_fields_source_flags():
    existing = Business(name="X", source_google=True, source_tripadvisor=False)
    record = {"source_tripadvisor": True, "source_bookingcom": True}
    merge_fields(existing, record)
    assert existing.source_google is True
    assert existing.source_tripadvisor is True
    assert existing.source_bookingcom is True
