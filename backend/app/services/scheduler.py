import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.user import User
from app.services.alert_service import check_alerts_for_user
from app.services.weather_client import weather_client

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def _run_scheduled_alert_checks() -> None:
    """Periodic background job evaluating severe weather alerts for active users."""
    db = SessionLocal()
    try:
        users = list(db.scalars(select(User).where(User.is_active.is_(True))))
        total_new = 0
        for user in users:
            try:
                _checked, _ext, new_alerts = await check_alerts_for_user(
                    db=db,
                    user=user,
                    weather_client=weather_client,
                )
                total_new += len(new_alerts)
            except Exception as exc:
                logger.warning("Alert check failed for user_id=%s: %s", user.id, exc)
        if total_new:
            logger.info("Scheduled alert check created %d new alert(s).", total_new)
    finally:
        db.close()


def start_scheduler() -> None:
    """Start APScheduler background polling when enabled by settings."""
    global _scheduler
    if not settings.ENABLE_SCHEDULER or _scheduler is not None:
        return
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _run_scheduled_alert_checks,
        trigger="interval",
        minutes=max(5, settings.ALERT_CHECK_INTERVAL_MINUTES),
        id="weathergpt_alert_check",
        replace_existing=True,
    )
    scheduler.start()
    _scheduler = scheduler
    logger.info(
        "Started alert scheduler (interval=%d min).",
        max(5, settings.ALERT_CHECK_INTERVAL_MINUTES),
    )


def stop_scheduler() -> None:
    """Gracefully shut down the background scheduler."""
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("Stopped alert scheduler.")
