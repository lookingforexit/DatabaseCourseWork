from app.repositories import bookings
from app.schemas.bookings import BookingResponse, PaymentResponse, CancellationResponse
from app.services.catalog import require


def create(engine, payload):
    with engine.begin() as conn:
        # Validate the database contract before committing.
        return BookingResponse.model_validate(bookings.create(conn, payload))


def pay(engine, booking_id, reference):
    with engine.begin() as conn:
        require(bookings.exists(conn, booking_id))
        return PaymentResponse.model_validate(bookings.pay(conn, booking_id, reference))


def cancel(engine, booking_id):
    with engine.begin() as conn:
        require(bookings.exists(conn, booking_id))
        return CancellationResponse.model_validate(bookings.cancel(conn, booking_id))


def detail(engine, booking_id):
    with engine.connect() as conn:
        return require(bookings.detail(conn, booking_id))
