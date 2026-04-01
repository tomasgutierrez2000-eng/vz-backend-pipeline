import pytest
from src.scraping.normalizer import (
    normalize_name, normalize_phone, normalize_coordinates,
    extract_ig_handle, classify_business_type, build_dedupe_key, normalize_record
)


def test_normalize_name():
    assert normalize_name("Posada El Rincón") == "posada el rincon"
    assert normalize_name("  Hôtel  Caribé  ") == "hotel caribe"
    assert normalize_name(None) is None


def test_normalize_phone_venezuelan():
    result = normalize_phone("0414-123-4567")
    assert result == "+584141234567"


def test_normalize_phone_international():
    result = normalize_phone("+58 212 9876543")
    assert result is not None
    assert result.startswith("+58")


def test_normalize_coordinates_valid():
    lat, lon = normalize_coordinates(10.5, -66.9)
    assert lat == 10.5
    assert lon == -66.9


def test_normalize_coordinates_out_of_bounds():
    lat, lon = normalize_coordinates(40.7, -74.0)  # New York
    assert lat is None
    assert lon is None


def test_normalize_coordinates_none():
    lat, lon = normalize_coordinates(None, None)
    assert lat is None
    assert lon is None


def test_extract_ig_handle():
    assert extract_ig_handle("https://www.instagram.com/posada_la_mar/") == "posada_la_mar"
    assert extract_ig_handle("@hotelcaracas") == "hotelcaracas"
    assert extract_ig_handle("no instagram here") is None


def test_classify_business_type():
    assert classify_business_type("Posada El Caribe", None) == "posada"
    assert classify_business_type("Hotel Royal", None) == "hotel"
    assert classify_business_type("Tours Los Roques", None) == "tours"


def test_build_dedupe_key_deterministic():
    key1 = build_dedupe_key("Posada El Mar", 10.5, -66.9, "+584141234567")
    key2 = build_dedupe_key("Posada El Mar", 10.5, -66.9, "+584141234567")
    assert key1 == key2
    assert len(key1) == 16


def test_normalize_record_full():
    raw = {
        "name": "Posada El Rincón Caribeño",
        "phone_raw": "0414-555-1234",
        "latitude": 11.0,
        "longitude": -63.5,
        "category": "Posada turística",
        "source_google": True,
    }
    result = normalize_record(raw)
    assert result["name_normalized"] == "posada el rincon caribeno"
    assert result["phone_e164"] == "+584145551234"
    assert result["latitude"] == 11.0
    assert result["business_type"] == "posada"
    assert result["dedupe_key"] is not None
