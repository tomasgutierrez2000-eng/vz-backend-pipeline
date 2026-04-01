import pytest
from datetime import datetime, timedelta
from src.scoring.engine import evaluate_signal, score_business, assign_tier
from src.db.models import Business, BusinessTier


def make_biz(**kwargs) -> Business:
    b = Business(name="Test", id="test-id")
    for k, v in kwargs.items():
        setattr(b, k, v)
    return b


def test_evaluate_equals_true():
    biz = make_biz(whatsapp_verified=True)
    signal = {"field": "whatsapp_verified", "condition": "equals", "value": True, "points": 25}
    assert evaluate_signal(biz, signal) == 25


def test_evaluate_equals_false():
    biz = make_biz(whatsapp_verified=False)
    signal = {"field": "whatsapp_verified", "condition": "equals", "value": True, "points": 25}
    assert evaluate_signal(biz, signal) == 0


def test_evaluate_gte():
    biz = make_biz(google_review_count=15)
    signal = {"field": "google_review_count", "condition": "gte", "value": 10, "points": 10}
    assert evaluate_signal(biz, signal) == 10


def test_evaluate_not_null():
    biz = make_biz(website="https://posada.com")
    signal = {"field": "website", "condition": "not_null", "points": 15}
    assert evaluate_signal(biz, signal) == 15


def test_evaluate_newer_than_days():
    biz = make_biz(ig_last_post_at=datetime.utcnow() - timedelta(days=10))
    signal = {"field": "ig_last_post_at", "condition": "newer_than_days", "value": 30, "points": 15}
    assert evaluate_signal(biz, signal) == 15


def test_evaluate_in_list():
    biz = make_biz(region="losroques")
    signal = {"field": "region", "condition": "in_list", "value": ["losroques", "merida"], "points": 10}
    assert evaluate_signal(biz, signal) == 10


def test_score_business_full():
    biz = make_biz(
        whatsapp_verified=True,
        website="https://test.com",
        google_review_count=20,
        google_rating=4.5,
        latitude=10.0,
        region="losroques",
    )
    signals = [
        {"name": "WhatsApp", "field": "whatsapp_verified", "condition": "equals", "value": True, "points": 25},
        {"name": "Website", "field": "website", "condition": "not_null", "points": 15},
        {"name": "Reviews", "field": "google_review_count", "condition": "gte", "value": 10, "points": 10},
    ]
    score, breakdown = score_business(biz, signals)
    assert score == 50
    assert breakdown["WhatsApp"] == 25


def test_assign_tier():
    assert assign_tier(80, {"A": {"min": 70, "max": 100}, "B": {"min": 40, "max": 69}, "C": {"min": 0, "max": 39}}) == BusinessTier.A
    assert assign_tier(55, {"A": {"min": 70, "max": 100}, "B": {"min": 40, "max": 69}, "C": {"min": 0, "max": 39}}) == BusinessTier.B
    assert assign_tier(20, {"A": {"min": 70, "max": 100}, "B": {"min": 40, "max": 69}, "C": {"min": 0, "max": 39}}) == BusinessTier.C
