from fastapi import APIRouter, status

from src.api.dependencies import AdminUserDep, CatalogServiceDep
from src.dtos import HallCreateRequest, HallResponse
from src.models import Hall

router = APIRouter(prefix="/api/halls", tags=["Залы"])


@router.get("", response_model=list[HallResponse])
def list_halls(catalog: CatalogServiceDep) -> list[Hall]:
    return catalog.get_halls()


@router.get("/{hall_id}", response_model=HallResponse)
def get_hall(hall_id: int, catalog: CatalogServiceDep) -> Hall:
    return catalog.get_hall(hall_id)


@router.post("", response_model=HallResponse, status_code=status.HTTP_201_CREATED)
def create_hall(request: HallCreateRequest, catalog: CatalogServiceDep, admin: AdminUserDep) -> Hall:
    return catalog.add_hall(**request.model_dump())
