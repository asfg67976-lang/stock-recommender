from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db_session
from app.infrastructure.db.analytics_repository import (
    PostgresAnalyticsRepository,
)
from app.infrastructure.db.async_repositories import (
    PostgresUserRepository,
    PostgresActionRepository,
)
from app.use_cases.archetype_use_cases import GenerateArchetypesUseCase
from app.presentation.api.archetype_schemas import (
    ArchetypeGenerateRequest,
    ArchetypeGenerateResponse,
)

router = APIRouter(prefix="/api/v1/archetypes", tags=["Archetypes"])


def get_archetype_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> GenerateArchetypesUseCase:
    return GenerateArchetypesUseCase(
        analytics_repo=PostgresAnalyticsRepository(session),
        user_repo=PostgresUserRepository(session),
        action_repo=PostgresActionRepository(session),
    )


@router.post("/generate", response_model=ArchetypeGenerateResponse)
async def generate_archetypes(
    req: ArchetypeGenerateRequest,
    use_case: GenerateArchetypesUseCase = Depends(get_archetype_use_case),
):
    try:
        result = await use_case.execute(
            n_per_archetype=req.n_per_archetype,
            n_actions=req.n_actions,
        )
        return ArchetypeGenerateResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))