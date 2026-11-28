from pydantic import BaseModel, ConfigDict, Field


class TransactionCreate(BaseModel):
    account_id: int
    transaction_type: str = Field(min_length=1, max_length=50)
    amount: float = Field(gt=0)
    description: str | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    transaction_type: str
    amount: float
    description: str | None
    created_at: str
