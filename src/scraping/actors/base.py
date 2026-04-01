from abc import ABC, abstractmethod
from typing import Any


class BaseActor(ABC):
    """Abstract base class for all Apify actor wrappers."""

    actor_id: str = ""

    def __init__(self, config: dict):
        self.config = config

    @abstractmethod
    def build_queries(self, regions: list[str], business_types: list[str]) -> list[dict]:
        """Return list of actor input dicts (one per run)."""
        ...

    @abstractmethod
    def parse_results(self, items: list[dict]) -> list[dict]:
        """Parse raw Apify items into intermediate dicts."""
        ...

    @abstractmethod
    def normalize_record(self, record: dict) -> dict:
        """Normalize a single parsed record to the canonical schema."""
        ...
