from fastapi import Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.service import Service


async def get_service_by_api_key(
    x_api_key: str = Header(...),
    db: AsyncSession = None,
) -> Service:
    result = await db.execute(select(Service).where(Service.api_key == x_api_key, Service.is_active == True))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return service
