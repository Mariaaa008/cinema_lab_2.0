from fastapi import APIRouter, status

from src.api.dependencies import AdminUserDep, ScheduleServiceDep
from src.dtos import MessageResponse, ScreeningCreateRequest, ScreeningResponse
from src.models import Screening

router = APIRouter(prefix="/api/screenings", tags=["Сеансы"])


@router.get("", response_model=list[ScreeningResponse])
def list_screenings(schedule: ScheduleServiceDep) -> list[Screening]:
    return schedule.get_screenings()


@router.get("/{screening_id}", response_model=ScreeningResponse)
def get_screening(screening_id: int, schedule: ScheduleServiceDep) -> Screening:
    return schedule.get_screening(screening_id)


@router.post("", response_model=ScreeningResponse, status_code=status.HTTP_201_CREATED)
def create_screening(
    request: ScreeningCreateRequest,
    schedule: ScheduleServiceDep,
    admin: AdminUserDep,
) -> Screening:
    return schedule.create_screening(request.movie_id, request.hall_id, request.start_time)


@router.delete("/{screening_id}", response_model=MessageResponse)
def delete_screening(screening_id: int, schedule: ScheduleServiceDep, admin: AdminUserDep) -> MessageResponse:
    schedule.delete_screening(screening_id)
    return MessageResponse(detail=f"Сеанс #{screening_id} удалён")
