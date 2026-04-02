import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Optional

import phonenumbers
from unidecode import unidecode

# Venezuela bounding box
VZ_LAT_MIN, VZ_LAT_MAX = 0.6, 12.5
VZ_LON_MIN, VZ_LON_MAX = -73.4, -59.8

_DATA_DIR = Path(__file__).parent.parent.parent / "data"
_regions_cache: Optional[dict] = None
_geonames_cache: Optional[dict] = None


def _load_regions() -> dict:
    global _regions_cache
    if _regions_cache is None:
        try:
            with open(_DATA_DIR / "venezuela_regions.json") as f:
                _regions_cache = json.load(f)["regions"]
        except Exception:
            _regions_cache = {}
    return _regions_cache


def _load_geonames() -> dict:
    """Returns {normalized_city_name: region_key}."""
    global _geonames_cache
    if _geonames_cache is None:
        try:
            with open(_DATA_DIR / "venezuela_geonames.json") as f:
                cities = json.load(f)["cities"]
            _geonames_cache = {c["normalized"]: c["region"] for c in cities}
        except Exception:
            _geonames_cache = {}
    return _geonames_cache


def assign_region(lat: Optional[float], lon: Optional[float],
                  city: Optional[str] = None,
                  address: Optional[str] = None) -> Optional[str]:
    """Return a Venezuelan region key, or None if undetermined."""
    # 1. Coordinate bounding-box lookup (most reliable)
    if lat is not None and lon is not None:
        try:
            lat_f, lon_f = float(lat), float(lon)
            for region_key, bbox in _load_regions().items():
                if (bbox["lat_min"] <= lat_f <= bbox["lat_max"] and
                        bbox["lon_min"] <= lon_f <= bbox["lon_max"]):
                    return region_key
        except (TypeError, ValueError):
            pass

    # 2. City name lookup
    geonames = _load_geonames()
    if city:
        city_norm = unidecode(city.lower().strip())
        if city_norm in geonames:
            return geonames[city_norm]

    # 3. Scan address for known city names
    if address:
        addr_norm = unidecode(address.lower())
        for city_norm, region_key in geonames.items():
            # Only match multi-char city names to avoid false positives
            if len(city_norm) >= 4 and city_norm in addr_norm:
                return region_key

    return None

IG_HANDLE_RE = re.compile(r"(?:instagram\.com/|@)([A-Za-z0-9_.]+)")
PHONE_CLEANUP_RE = re.compile(r"[^\d+]")


def normalize_name(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    n = unicodedata.normalize("NFKD", name)
    n = unidecode(n).lower().strip()
    n = re.sub(r"\s+", " ", n)
    n = re.sub(r"[^\w\s]", "", n)
    return n


def normalize_phone(raw: Optional[str], default_region: str = "VE") -> Optional[str]:
    if not raw:
        return None
    cleaned = PHONE_CLEANUP_RE.sub("", raw.strip())
    for attempt in [raw, f"+58{cleaned[-10:]}" if len(cleaned) >= 10 else None]:
        if not attempt:
            continue
        try:
            parsed = phonenumbers.parse(attempt, default_region)
            if phonenumbers.is_valid_number(parsed):
                return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        except Exception:
            pass
    return None


def normalize_coordinates(lat: Optional[float], lon: Optional[float]) -> tuple[Optional[float], Optional[float]]:
    if lat is None or lon is None:
        return None, None
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None, None
    if VZ_LAT_MIN <= lat <= VZ_LAT_MAX and VZ_LON_MIN <= lon <= VZ_LON_MAX:
        return lat, lon
    return None, None


def extract_ig_handle(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    m = IG_HANDLE_RE.search(text)
    return m.group(1).lower() if m else None


def classify_business_type(name: Optional[str], category: Optional[str]) -> Optional[str]:
    combined = f"{name or ''} {category or ''}".lower()
    mapping = {
        "posada": "posada",
        "hotel": "hotel",
        "hospedaje": "hospedaje",
        "alojamiento": "alojamiento",
        "resort": "hotel",
        "lodge": "hotel",
        "tour": "tours",
        "transfer": "transfer",
        "restaurante": "restaurante",
        "restaurant": "restaurante",
        "cafe": "restaurante",
    }
    for keyword, btype in mapping.items():
        if keyword in combined:
            return btype
    return "alojamiento"


def build_dedupe_key(name: Optional[str], lat: Optional[float], lon: Optional[float],
                     phone: Optional[str]) -> str:
    name_part = normalize_name(name) or ""
    if lat and lon:
        geo_part = f"{round(lat, 3)},{round(lon, 3)}"
    else:
        geo_part = ""
    phone_part = phone or ""
    raw = f"{name_part}|{geo_part}|{phone_part}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def normalize_record(record: dict) -> dict:
    name = record.get("name")
    lat, lon = normalize_coordinates(record.get("latitude"), record.get("longitude"))
    phone = normalize_phone(record.get("phone_raw"))

    ig_handle = record.get("ig_handle") or extract_ig_handle(record.get("website"))

    return {
        **record,
        "name_normalized": normalize_name(name),
        "phone_e164": phone,
        "latitude": lat,
        "longitude": lon,
        "ig_handle": ig_handle,
        "business_type": classify_business_type(name, record.get("category")),
        "dedupe_key": build_dedupe_key(name, lat, lon, phone),
        "region": assign_region(lat, lon, record.get("city"), record.get("address")),
    }
