from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.bank_account import BankAccount


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("bank_accounts.id"))
    transaction_type: Mapped[str] = mapped_column(String(20))  # 'deposit', 'withdrawal', 'transfer'
    amount: Mapped[Numeric] = mapped_column(Numeric(precision=15, scale=2))
    description: Mapped[str | None] = mapped_column(String(500), default=None)
    timestamp: Mapped[str] = mapped_column(String(50))

    account: Mapped[BankAccount] = relationship(back_populates="transactions")
