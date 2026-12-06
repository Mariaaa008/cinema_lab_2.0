from fastapi import APIRouter, Response, status

from src.api.dependencies import BookingServiceDep, CurrentUserDep
from src.api.params import BookingId
from src.api.responses import (
    AUTHENTICATED,
    CONFLICT,
    FORBIDDEN,
    NOT_FOUND,
    error_response,
    success_response,
)
from src.dtos import BookingCreateRequest, BookingResponse
from src.models import Booking

router = APIRouter(prefix="/bookings", tags=["Бронирования"])


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Купить билеты",
    response_description="Созданное бронирование с кодом билета",
    responses={
        **success_response(201, "Созданное бронирование с кодом билета"),
        **AUTHENTICATED,
        400: error_response("Места нет в зале или выбрано слишком много мест", "Места 9-9 нет в этом зале"),
        404: error_response("Сеанс не найден", "Сеанс #42 не найден"),
        **CONFLICT,
    },
)
def create_booking(request: BookingCreateRequest, user: CurrentUserDep, booking_service: BookingServiceDep) -> Booking:
    """Покупает от 1 до 10 мест на сеанс одной транзакцией.

    Если хотя бы одно место занято — ничего не покупается (ошибка 409).
    После покупки клиенту отправляется уведомление.
    """
    return booking_service.book_seats(user.id, request.screening_id, request.seat_ids)


@router.get(
    "/my",
    response_model=list[BookingResponse],
    summary="Мои билеты",
    response_description="Бронирования текущего пользователя (может быть пустым)",
    responses={**success_response(200, "Бронирования текущего пользователя (может быть пустым)"), **AUTHENTICATED},
)
def list_my_bookings(user: CurrentUserDep, booking_service: BookingServiceDep) -> list[Booking]:
    """Возвращает все бронирования пользователя из заголовка `X-User-Id`."""
    return booking_service.get_user_bookings(user.id)


@router.delete(
    "/{booking_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Отменить бронирование",
    response_description="Бронирование отменено, места освобождены; тело ответа пустое",
    responses={
        **success_response(204, "Бронирование отменено, места освобождены; тело ответа пустое"),
        **AUTHENTICATED,
        **FORBIDDEN,
        **NOT_FOUND,
    },
)
def cancel_booking(booking_id: BookingId, user: CurrentUserDep, booking_service: BookingServiceDep) -> Response:
    """Отменяет бронирование и освобождает места. Отменить можно только своё бронирование."""
    booking_service.cancel_booking(booking_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{booking_id}/qr.png",
    response_class=Response,
    summary="QR-код билета",
    response_description="PNG-изображение QR-кода",
    responses={
        200: {"content": {"image/png": {}}, "description": "PNG-изображение QR-кода"},
        **AUTHENTICATED,
        **FORBIDDEN,
        **NOT_FOUND,
    },
)
def get_booking_qr(booking_id: BookingId, user: CurrentUserDep, booking_service: BookingServiceDep) -> Response:
    """Возвращает QR-код билета, который показывают на входе в зал. Доступен только владельцу."""
    png_bytes = booking_service.render_ticket_qr_png(booking_id, user.id)
    return Response(content=png_bytes, media_type="image/png")
