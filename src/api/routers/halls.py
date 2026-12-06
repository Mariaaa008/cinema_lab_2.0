from fastapi import APIRouter, status

from src.api.dependencies import AdminUserDep, CatalogServiceDep
from src.api.params import HallId
from src.api.responses import ADMIN_ONLY, NOT_FOUND, VALIDATION_ERROR, success_response
from src.dtos import HallCreateRequest, HallResponse
from src.models import Hall

router = APIRouter(prefix="/halls", tags=["Залы"])


@router.get(
    "",
    response_model=list[HallResponse],
    summary="Все залы",
    response_description="Список залов (может быть пустым)",
    responses={**success_response(200, "Список залов (может быть пустым)")},
)
def list_halls(catalog: CatalogServiceDep) -> list[Hall]:
    """Возвращает все залы кинотеатра."""
    return catalog.get_halls()


@router.get(
    "/{hall_id}",
    response_model=HallResponse,
    summary="Зал по ID",
    response_description="Найденный зал",
    responses={**success_response(200, "Найденный зал"), **NOT_FOUND, **VALIDATION_ERROR},
)
def get_hall(hall_id: HallId, catalog: CatalogServiceDep) -> Hall:
    """Возвращает зал с количеством рядов и мест."""
    return catalog.get_hall(hall_id)


@router.post(
    "",
    response_model=HallResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить зал",
    response_description="Созданный зал",
    responses={**success_response(201, "Созданный зал"), **ADMIN_ONLY},
)
def create_hall(request: HallCreateRequest, catalog: CatalogServiceDep, admin: AdminUserDep) -> Hall:
    """Добавляет зал размером от 1×1 до 50×50 мест. **Только для администратора.**"""
    return catalog.add_hall(**request.model_dump())
