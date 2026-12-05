from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
import models
from database import get_db
from schemas import ReadingResponse, ReadingCreate, ReadingUpdate
from auth import CurrentUser

router = APIRouter()

@router.get("", response_model=list[ReadingResponse])
async def get_sensor_readings( db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(models.Reading).options(selectinload(models.Reading.author)).order_by(models.Reading.date_timestamp.desc()))
    sensor_readings = result.scalars().all()
    return sensor_readings


@router.get("/{sensor_reading_id}", response_model=ReadingResponse)
async def get_sensor_reading(sensor_reading_id:int, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(models.Reading).where(models.Reading.id == sensor_reading_id).options(selectinload(models.Reading.author)))
    reading = result.scalars().first()
    if reading:
        return reading
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sensor reading not found")

@router.post("", response_model=ReadingResponse, status_code = status.HTTP_201_CREATED)
async def create_reading(reading: ReadingCreate, current_user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]):
    new_reading = models.Reading(
        sensor = reading.sensor,
        content = reading.content,
        user_id = current_user.id
    )
    db.add(new_reading)
    await db.commit()
    await db.refresh(new_reading, attribute_names=["author"])
    return new_reading


@router.put("/{reading_id}", response_model = ReadingResponse)
async def update_reading_full(
    reading_id: int,
    reading_data: ReadingCreate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    result = await db.execute(select(models.Reading).where(models.Reading.id == reading_id))
    reading = result.scalars().first()
    if not reading:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reading not found")
    if reading.user_id != current_user.id:
        raise HTTPException(
            status_code = status.HTTP_403_FORBIDDEN,
            detail = "Not authorized to update this reading",
            headers = {"WWW-Authenticate": "Bearer"}
        )
    reading.sensor = reading_data.sensor
    reading.content = reading_data.content
    
    await db.commit()
    await db.refresh(reading, attribute_names=["author"])
    return reading


@router.patch("/{reading_id}", response_model=ReadingResponse)
async def update_reading_partial(
    reading_id: int, 
    reading_data: ReadingUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    result = await db.execute(select(models.Reading).where(models.Reading.id == reading_id))
    reading = result.scalars().first()
    if not reading:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reading not found")
    if reading.user_id != current_user.id:
        raise HTTPException(
            status_code = status.HTTP_403_FORBIDDEN,
            detail = "Not authorized to update this reading",
            headers = {"WWW-Authenticate": "Bearer"}
        )
    update_data = reading_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(reading, field, value)
    await db.commit()
    await db.refresh(reading, attribute_names=["author"])
    return reading


@router.delete("/{reading_id}", status_code = status.HTTP_204_NO_CONTENT)
async def delete_reading(reading_id:int, current_user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(models.Reading).where(models.Reading.id == reading_id))
    reading = result.scalars().first()
    if not reading:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reading not found")
    if reading.user_id != current_user.id:
        raise HTTPException(
            status_code = status.HTTP_403_FORBIDDEN,
            detail = "Not authorized to update this reading",
            headers = {"WWW-Authenticate": "Bearer"}
        )
    await db.delete(reading)
    await db.commit()