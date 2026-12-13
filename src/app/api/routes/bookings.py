from typing import Annotated, Literal
from fastapi import APIRouter, Depends, Query
from app.db.dependencies import get_engine
from app.schemas.bookings import (
    BookingRequest,
    BookingResponse,
    BookingDetail,
    BookingSummary,
    PaymentRequest,
    PaymentResponse,
    CancellationResponse,
)
from app.schemas.entities import Page, PositiveId
from app.services import bookings as service
from app.repositories import bookings as repository

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingResponse, status_code=201)
def create(payload: BookingRequest, engine=Depends(get_engine)):
    return service.create(engine, payload.model_dump())


@router.get("", response_model=Page[BookingSummary])
def listing(
    customer_id: PositiveId | None = None,
    flight_id: PositiveId | None = None,
    status: Literal["pending", "paid", "cancelled"] | None = None,
    direction: Literal["asc", "desc"] = "desc",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    engine=Depends(get_engine),
):
    with engine.connect() as conn:
        return repository.listing(
            conn, customer_id, flight_id, status, limit, offset, direction
        )


@router.get("/{booking_id}", response_model=BookingDetail)
def get(booking_id: PositiveId, engine=Depends(get_engine)):
    return service.detail(engine, booking_id)


@router.post("/{booking_id}/payment", response_model=PaymentResponse)
def pay(booking_id: PositiveId, payload: PaymentRequest, engine=Depends(get_engine)):
    return service.pay(engine, booking_id, payload.payment_reference)


@router.post("/{booking_id}/cancel", response_model=CancellationResponse)
def cancel(booking_id: PositiveId, engine=Depends(get_engine)):
    return service.cancel(engine, booking_id)
