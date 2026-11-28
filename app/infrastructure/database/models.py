"""SQLAlchemy ORM models for URL Shortener."""

from datetime import datetime, timezone
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    func,
)
from app.infrastructure.database.session import Base
from app.domain.entities.short_url import ShortURL
from app.domain.entities.click_event import ClickEvent


class URLModel(Base):
    """Persistent model for shortened URLs."""

    __tablename__ = "urls"

    id = Column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    short_code = Column(String(32), unique=True, nullable=False, index=True)
    long_url = Column(Text, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True, index=True)
    is_active = Column(Boolean, nullable=False, default=True, server_default="true")
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    def to_domain(self) -> ShortURL:
        """Convert ORM model to domain entity."""
        return ShortURL(
            id=self.id,
            short_code=self.short_code,
            long_url=self.long_url,
            created_at=self.created_at,
            updated_at=self.updated_at,
            expires_at=self.expires_at,
            is_active=self.is_active,
        )

    @classmethod
    def from_domain(cls, entity: ShortURL) -> "URLModel":
        """Convert domain entity to ORM model."""
        return cls(
            id=entity.id if entity.id > 0 else None,
            short_code=entity.short_code,
            long_url=entity.long_url,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            expires_at=entity.expires_at,
            is_active=entity.is_active,
        )


class ClickEventModel(Base):
    """Persistent model for click analytics."""

    __tablename__ = "analytics"

    id = Column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    event_id = Column(String(36), unique=True, nullable=False, index=True)
    short_code = Column(String(32), nullable=False, index=True)
    clicked_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        index=True,
    )
    user_agent = Column(Text, nullable=True)
    referer = Column(Text, nullable=True)
    device_category = Column(String(32), nullable=True)
    browser_category = Column(String(32), nullable=True)
    os_category = Column(String(32), nullable=True)

    __table_args__ = (
        Index("idx_analytics_code_time", "short_code", "clicked_at"),
    )

    def to_domain(self) -> ClickEvent:
        """Convert ORM model to domain entity."""
        return ClickEvent(
            event_id=self.event_id,
            short_code=self.short_code,
            clicked_at=self.clicked_at,
            user_agent=self.user_agent,
            referer=self.referer,
            device_category=self.device_category,
            browser_category=self.browser_category,
            os_category=self.os_category,
        )

    @classmethod
    def from_domain(cls, entity: ClickEvent) -> "ClickEventModel":
        """Convert domain entity to ORM model."""
        return cls(
            event_id=entity.event_id,
            short_code=entity.short_code,
            clicked_at=entity.clicked_at,
            user_agent=entity.user_agent,
            referer=entity.referer,
            device_category=entity.device_category,
            browser_category=entity.browser_category,
            os_category=entity.os_category,
        )
