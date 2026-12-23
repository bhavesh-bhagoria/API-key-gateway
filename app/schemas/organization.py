from pydantic import BaseModel, ConfigDict, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    plan_id: int


class OrganizationResponse(BaseModel):
    id: int
    name: str
    plan_id: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)

class PlanUpdate(BaseModel):
    plan_id: int = Field(gt=0)