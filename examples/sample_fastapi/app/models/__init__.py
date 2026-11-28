"""SQLAlchemy models, one module per table.

Every model is imported here so they are all registered with `Base.metadata`
(and string relationship targets resolve) as soon as `app.models` is imported.
"""
from app.models.bank_account import BankAccount
from app.models.item import Item
from app.models.transaction import Transaction
from app.models.user import User

__all__ = ["BankAccount", "Item", "Transaction", "User"]
