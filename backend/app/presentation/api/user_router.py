from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.interfaces import IUserService, UserInputDTO
from app.domain.services import UserService
from app.infrastructure.database import get_db_session
from app.infrastructure.db.async_repositories import PostgresUserRepository
from app.presentation.api.user_schemas import (
    UserCreateUpdateSchema, UserResponseSchema,
)

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


def get_user_service(
    session: AsyncSession = Depends(get_db_session),
) -> IUserService:
    return UserService(PostgresUserRepository(session))


@router.post(
    "/", response_model=UserResponseSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_user(
    data: UserCreateUpdateSchema,
    service: IUserService = Depends(get_user_service),
):
    try:
        dto = UserInputDTO(**data.model_dump())
        return await service.register_user(dto)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/", response_model=List[UserResponseSchema])
async def get_all_users(
    service: IUserService = Depends(get_user_service),
):
    return await service.get_all_users()


@router.get("/{user_id}", response_model=UserResponseSchema)
async def get_user(
    user_id: int,
    service: IUserService = Depends(get_user_service),
):
    try:
        return await service.get_user(user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/{user_id}", response_model=UserResponseSchema)
async def update_user(
    user_id: int,
    data: UserCreateUpdateSchema,
    service: IUserService = Depends(get_user_service),
):
    try:
        dto = UserInputDTO(**data.model_dump())
        return await service.update_user(user_id, dto)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    service: IUserService = Depends(get_user_service),
):
    try:
        await service.delete_user(user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))