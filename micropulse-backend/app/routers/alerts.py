from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, update
from datetime import datetime, timezone

from app.database import get_db
from app.core.auth import get_current_active_user
from app.models.user import User
from app.models.service import Service
from app.models.alert import Alert

router = APIRouter(tags=["alerts"])


@router.get("/alerts")
async def get_all_alerts(
    db: AsyncSession   = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get all unresolved alerts for all services belonging to current user."""
    # Get user's service IDs
    services_result = await db.execute(
        select(Service.id).where(Service.user_id == current_user.id)
    )
    service_ids = [row[0] for row in services_result.fetchall()]

    if not service_ids:
        return []

    alerts_result = await db.execute(
        select(Alert)
        .where(Alert.service_id.in_(service_ids))
        .order_by(desc(Alert.created_at))
        .limit(50)
    )
    alerts = alerts_result.scalars().all()

    return [
        {
            "id":          a.id,
            "service_id":  a.service_id,
            "alert_type":  a.alert_type,
            "message":     a.message,
            "is_resolved": a.is_resolved,
            "created_at":  a.created_at.isoformat(),
            "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
        }
        for a in alerts
    ]


@router.get("/alerts/service/{service_id}")
async def get_service_alerts(
    service_id: str,
    db: AsyncSession   = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result  = await db.execute(
        select(Service).where(
            Service.id      == service_id,
            Service.user_id == current_user.id,
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Service not found")

    alerts_result = await db.execute(
        select(Alert)
        .where(Alert.service_id == service_id)
        .order_by(desc(Alert.created_at))
        .limit(50)
    )
    alerts = alerts_result.scalars().all()

    return [
        {
            "id":          a.id,
            "service_id":  a.service_id,
            "alert_type":  a.alert_type,
            "message":     a.message,
            "is_resolved": a.is_resolved,
            "created_at":  a.created_at.isoformat(),
            "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
        }
        for a in alerts
    ]


@router.put("/alerts/{alert_id}/resolve")
async def resolve_alert(
    alert_id: str,
    db: AsyncSession   = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    alert_result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert        = alert_result.scalar_one_or_none()

    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    # Verify alert belongs to current user's service
    svc_result = await db.execute(
        select(Service).where(
            Service.id      == alert.service_id,
            Service.user_id == current_user.id,
        )
    )
    if not svc_result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Forbidden")

    alert.is_resolved = True
    alert.resolved_at = datetime.now(timezone.utc)
    await db.commit()

    return {"resolved": True, "alert_id": alert_id}
