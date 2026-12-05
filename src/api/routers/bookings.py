from fastapi import APIRouter, Response, status

from src.api.dependencies import BookingServiceDep, CurrentUserDep
from src.dtos import BookingCreateRequest, BookingResponse, MessageResponse
from src.models import Booking

router = APIRouter(prefix="/api/bookings", tags=["Бронирования"])


@router.post("", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
def create_booking(
    request: BookingCreateRequest,
    user: CurrentUserDep,
    booking_service: BookingServiceDep,
) -> Booking:
    return booking_service.book_seats(user.id, request.screening_id, request.seat_ids)


@router.get("/my", response_model=list[BookingResponse])
def list_my_bookings(user: CurrentUserDep, booking_service: BookingServiceDep) -> list[Booking]:
    return booking_service.get_user_bookings(user.id)


@router.delete("/{booking_id}", response_model=MessageResponse)
def cancel_booking(booking_id: int, user: CurrentUserDep, booking_service: BookingServiceDep) -> MessageResponse:
    booking_service.cancel_booking(booking_id, user.id)
    return MessageResponse(detail=f"Бронирование #{booking_id} отменено")


@router.get("/{booking_id}/qr.png", response_class=Response)
def get_booking_qr(booking_id: int, user: CurrentUserDep, booking_service: BookingServiceDep) -> Response:
    png_bytes = booking_service.render_ticket_qr_png(booking_id, user.id)
    return Response(content=png_bytes, media_type="image/png")
