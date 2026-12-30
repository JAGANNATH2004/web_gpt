from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AlertPreference(Base):
    __tablename__ = "alert_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    alerts_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    heatwave_temp_c: Mapped[float] = mapped_column(Float, default=40.0, nullable=False)
    heavy_rain_mm: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)
    high_wind_kmh: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="alert_preference")


class WeatherAlert(Base):
    __tablename__ = "weather_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    location_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("saved_locations.id", ondelete="CASCADE"), index=True, nullable=True
    )
    city_name: Mapped[str] = mapped_column(String(120), nullable=False)
    alert_type: Mapped[str] = mapped_column(String(50), nullable=False)  # heatwave | heavy_rain | storm | advisory
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # low | moderate | high | severe
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    threshold_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="alerts")
    location: Mapped["SavedLocation | None"] = relationship("SavedLocation", back_populates="alerts")
