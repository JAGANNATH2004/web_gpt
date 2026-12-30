from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SavedLocationCreate(BaseModel):
    city_name: str = Field(..., min_length=2, max_length=120)
    is_default: bool = False


class SavedLocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    city_name: str
    region: str | None = None
    country: str | None = None
    latitude: float
    longitude: float
    is_default: bool
    created_at: datetime


class AlertPreferenceUpdate(BaseModel):
    alerts_enabled: bool = True
    heatwave_temp_c: float = Field(default=40.0, ge=25.0, le=55.0)
    heavy_rain_mm: float = Field(default=20.0, ge=1.0, le=300.0)
    high_wind_kmh: float = Field(default=50.0, ge=15.0, le=200.0)


class AlertPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    alerts_enabled: bool
    heatwave_temp_c: float
    heavy_rain_mm: float
    high_wind_kmh: float
    updated_at: datetime


class WeatherAlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    location_id: int | None = None
    city_name: str
    alert_type: str
    severity: str
    title: str
    description: str
    threshold_value: float | None = None
    is_read: bool
    triggered_at: datetime


class AlertCheckResponse(BaseModel):
    checked_locations: int
    new_alerts_count: int
    external_alerts_checked: bool
    alerts: list[WeatherAlertResponse]
