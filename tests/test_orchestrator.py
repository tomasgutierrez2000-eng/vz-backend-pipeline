import pytest
from unittest.mock import MagicMock, patch


def test_scraping_orchestrator_init():
    config = {
        "apify": {
            "max_concurrent_actors": 1,
            "poll_interval_seconds": 5,
            "max_retries": 1,
        }
    }
    from src.scraping.orchestrator import ScrapingOrchestrator
    orch = ScrapingOrchestrator(config)
    assert orch.max_concurrent == 1
    assert orch.poll_interval == 5


def test_google_maps_build_queries():
    from src.scraping.actors.google_maps import GoogleMapsActor
    actor = GoogleMapsActor({})
    queries = actor.build_queries(["Caracas"], ["hotel", "posada"])
    assert len(queries) == 2
    assert "Venezuela" in queries[0]["searchStringsArray"][0]


def test_instagram_build_queries():
    from src.scraping.actors.instagram import InstagramHashtagActor
    actor = InstagramHashtagActor({})
    queries = actor.build_queries([], [])
    assert len(queries) == 1
    assert "hashtags" in queries[0]


def test_google_maps_parse_results():
    from src.scraping.actors.google_maps import GoogleMapsActor
    actor = GoogleMapsActor({})
    items = [{
        "placeId": "abc123",
        "title": "Posada La Mar",
        "address": "Caracas",
        "phone": "0212-123-4567",
        "location": {"lat": 10.5, "lng": -66.9},
        "totalScore": 4.5,
        "reviewsCount": 42,
    }]
    parsed = actor.parse_results(items)
    assert len(parsed) == 1
    assert parsed[0]["google_place_id"] == "abc123"
    assert parsed[0]["google_rating"] == 4.5
