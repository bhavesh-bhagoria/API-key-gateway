from pydantic import BaseModel, ConfigDict, Field


class APIKeyCreate(BaseModel):
    organization_id: int
    label: str = Field(min_length=2, max_length=100)


class APIKeyResponse(BaseModel):
    id: int
    organization_id: int
    label: str
    key_prefix: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class APIKeyCreated(APIKeyResponse):
    api_key: str