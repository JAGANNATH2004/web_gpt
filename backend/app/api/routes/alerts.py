from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.alert import WeatherAlert
from app.models.user import SavedLocation, User
from app.schemas.alerts import (
    AlertCheckResponse,
    AlertPreferenceResponse,
    AlertPreferenceUpdate,
    SavedLocationCreate,
    SavedLocationResponse,
    WeatherAlertResponse,
)
from app.services.alert_service import check_alerts_for_user, get_or_create_preference
from app.services.weather_client import (
    LocationNotFoundError,
    WeatherClient,
    WeatherServiceError,
    get_weather_client,
)

locations_router = APIRouter(prefix="/api/locations", tags=["Saved Locations"])
alerts_router = APIRouter(prefix="/api/alerts", tags=["Weather Alerts"])


# --- Saved Locations ---


@locations_router.get("", response_model=list[SavedLocationResponse])
def list_locations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SavedLocation]:
    """List the authenticated user's saved locations."""
    return list(
        db.scalars(
            select(SavedLocation)
            .where(SavedLocation.user_id == current_user.id)
            .order_by(SavedLocation.is_default.desc(), SavedLocation.created_at.asc())
        )
    )


@locations_router.post("", response_model=SavedLocationResponse, status_code=status.HTTP_201_CREATED)
async def add_location(
    payload: SavedLocationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    weather_client: WeatherClient = Depends(get_weather_client),
) -> SavedLocation:
    """Geocode and save a city for forecasts and severe weather alert monitoring."""
    try:
        resolved = await weather_client.resolve_location(city=payload.city_name)
    except LocationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except (WeatherServiceError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    existing = db.scalar(
        select(SavedLocation).where(
            SavedLocation.user_id == current_user.id,
            SavedLocation.city_name == resolved.name,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{resolved.name} is already in your saved locations.",
        )

    existing_count = len(
        list(db.scalars(select(SavedLocation.id).where(SavedLocation.user_id == current_user.id)))
    )
    make_default = payload.is_default or existing_count == 0
    if make_default:
        db.execute(
            update(SavedLocation)
            .where(SavedLocation.user_id == current_user.id)
            .values(is_default=False)
        )

    location = SavedLocation(
        user_id=current_user.id,
        city_name=resolved.name,
        region=resolved.region,
        country=resolved.country,
        latitude=resolved.latitude,
        longitude=resolved.longitude,
        is_default=make_default,
    )
    db.add(location)
    db.commit()
    db.refresh(location)
    return location


@locations_router.patch("/{location_id}/default", response_model=SavedLocationResponse)
def set_default_location(
    location_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedLocation:
    """Mark one of the user's saved locations as default."""
    location = db.scalar(
        select(SavedLocation).where(
            SavedLocation.id == location_id,
            SavedLocation.user_id == current_user.id,
        )
    )
    if location is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found.")

    db.execute(
        update(SavedLocation)
        .where(SavedLocation.user_id == current_user.id)
        .values(is_default=False)
    )
    location.is_default = True
    db.commit()
    db.refresh(location)
    return location


@locations_router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_location(
    location_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Remove a saved location and its associated alerts."""
    location = db.scalar(
        select(SavedLocation).where(
            SavedLocation.id == location_id,
            SavedLocation.user_id == current_user.id,
        )
    )
    if location is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found.")
    db.delete(location)
    db.commit()


# --- Weather Alerts & Preferences ---


@alerts_router.get("/preferences", response_model=AlertPreferenceResponse)
def get_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AlertPreferenceResponse:
    """Get the authenticated user's severe weather alert thresholds."""
    pref = get_or_create_preference(db, current_user)
    return AlertPreferenceResponse.model_validate(pref)


@alerts_router.put("/preferences", response_model=AlertPreferenceResponse)
def update_preferences(
    payload: AlertPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AlertPreferenceResponse:
    """Update the authenticated user's severe weather alert thresholds."""
    pref = get_or_create_preference(db, current_user)
    pref.alerts_enabled = payload.alerts_enabled
    pref.heatwave_temp_c = payload.heatwave_temp_c
    pref.heavy_rain_mm = payload.heavy_rain_mm
    pref.high_wind_kmh = payload.high_wind_kmh
    db.commit()
    db.refresh(pref)
    return AlertPreferenceResponse.model_validate(pref)


@alerts_router.get("/active", response_model=list[WeatherAlertResponse])
def list_alerts(
    unread_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WeatherAlert]:
    """List severe weather alerts for the authenticated user."""
    stmt = select(WeatherAlert).where(WeatherAlert.user_id == current_user.id)
    if unread_only:
        stmt = stmt.where(WeatherAlert.is_read.is_(False))
    stmt = stmt.order_by(WeatherAlert.triggered_at.desc(), WeatherAlert.id.desc()).limit(limit)
    return list(db.scalars(stmt))


@alerts_router.post("/check", response_model=AlertCheckResponse)
async def trigger_alert_check(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    weather_client: WeatherClient = Depends(get_weather_client),
) -> AlertCheckResponse:
    """Run an immediate severe weather alert evaluation across saved locations."""
    checked_count, external_checked, new_alerts = await check_alerts_for_user(
        db=db,
        user=current_user,
        weather_client=weather_client,
    )
    return AlertCheckResponse(
        checked_locations=checked_count,
        new_alerts_count=len(new_alerts),
        external_alerts_checked=external_checked,
        alerts=[WeatherAlertResponse.model_validate(a) for a in new_alerts],
    )


@alerts_router.patch("/{alert_id}/read", response_model=WeatherAlertResponse)
def mark_alert_read(
    alert_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WeatherAlert:
    """Mark a single weather alert as read."""
    alert = db.scalar(
        select(WeatherAlert).where(
            WeatherAlert.id == alert_id,
            WeatherAlert.user_id == current_user.id,
        )
    )
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    alert.is_read = True
    db.commit()
    db.refresh(alert)
    return alert


@alerts_router.post("/read-all", status_code=status.HTTP_200_OK)
def mark_all_alerts_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Mark all weather alerts for the authenticated user as read."""
    result = db.execute(
        update(WeatherAlert)
        .where(WeatherAlert.user_id == current_user.id, WeatherAlert.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return {"marked_read": int(result.rowcount or 0)}
