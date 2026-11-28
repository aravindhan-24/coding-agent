from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List
from .. import models, schemas
from ..core import database
from ..crud import bank_account_crud

router = APIRouter(
    prefix="/bank-accounts",
    tags=["Bank Accounts"]
)

@router.post("/", response_model=schemas.BankAccount)
def create_bank_account(account: schemas.BankAccountCreate, db: Session = Depends(database.get_db)):
    return bank_account_crud.create_bank_account(db=db, account=account)

@router.get("/", response_model=List[schemas.BankAccount])
def read_bank_accounts(skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    accounts = bank_account_crud.get_bank_accounts(db, skip=skip, limit=limit)
    return accounts

@router.get("/{account_id}", response_model=schemas.BankAccount)
def read_bank_account(account_id: int, db: Session = Depends(database.get_db)):
    db_account = bank_account_crud.get_bank_account(db, account_id=account_id)
    if db_account is None:
        raise HTTPException(status_code=404, detail="Bank account not found")
    return db_account

@router.put("/{account_id}", response_model=schemas.BankAccount)
def update_bank_account(account_id: int, account: schemas.BankAccountUpdate, db: Session = Depends(database.get_db)):
    db_account = bank_account_crud.update_bank_account(db, account_id=account_id, account=account)
    if db_account is None:
        raise HTTPException(status_code=404, detail="Bank account not found")
    return db_account

@router.delete("/{account_id}")
def delete_bank_account(account_id: int, db: Session = Depends(database.get_db)):
    db_account = bank_account_crud.delete_bank_account(db, account_id=account_id)
    if db_account is None:
        raise HTTPException(status_code=404, detail="Bank account not found")
    return {"message": "Bank account deleted successfully"}

@router.post("/{account_id}/deposit")
def deposit_money(account_id: int, transaction: schemas.TransactionCreate, db: Session = Depends(database.get_db)):
    return bank_account_crud.deposit(db, account_id=account_id, amount=transaction.amount)

@router.post("/{account_id}/withdraw")
def withdraw_money(account_id: int, transaction: schemas.TransactionCreate, db: Session = Depends(database.get_db)):
    return bank_account_crud.withdraw(db, account_id=account_id, amount=transaction.amount)

@router.get("/{account_id}/balance")
def get_balance(account_id: int, db: Session = Depends(database.get_db)):
    balance = bank_account_crud.get_balance(db, account_id=account_id)
    if balance is None:
        raise HTTPException(status_code=404, detail="Bank account not found")
    return {"account_id": account_id, "balance": balance}

@router.get("/{account_id}/transactions")
def get_transactions(account_id: int, skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    transactions = bank_account_crud.get_transactions(db, account_id=account_id, skip=skip, limit=limit)
    return transactions
