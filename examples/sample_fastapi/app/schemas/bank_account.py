from pydantic import BaseModel, ConfigDict, Field


class BankAccountCreate(BaseModel):
    account_number: str = Field(min_length=1, max_length=50)
    account_type: str = Field(min_length=1, max_length=50)
    balance: float = Field(gt=0)
    user_id: int


class BankAccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_number: str
    account_type: str
    balance: float
    user_id: int
