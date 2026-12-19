from pydantic import BaseModel, Field


class UserCreateUpdateSchema(BaseModel):
    name: str = Field(..., example="Алексей")
    age: int = Field(..., ge=18, le=100, example=25)
    gender: str = Field(..., example="М")
    region: str = Field(..., example="Москва")
    budget: float = Field(..., ge=0, example=50000.0)
    strategy: str = Field(..., example="Агрессивная")


class UserResponseSchema(UserCreateUpdateSchema):
    id: int

    class Config:
        from_attributes = True