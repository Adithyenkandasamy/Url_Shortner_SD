"""Domain interfaces package."""

from app.domain.interfaces.url_repository import URLRepository
from app.domain.interfaces.cache_repository import CacheRepository
from app.domain.interfaces.id_generator import IDGenerator
from app.domain.interfaces.event_publisher import EventPublisher
from app.domain.interfaces.analytics_repository import AnalyticsRepository

__all__ = [
    "URLRepository",
    "CacheRepository",
    "IDGenerator",
    "EventPublisher",
    "AnalyticsRepository",
]
