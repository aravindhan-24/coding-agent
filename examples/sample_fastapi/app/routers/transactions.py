from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from .. import models, schemas
from ..core import database
from ..crud import transaction_crud

router = APIRouter(
    prefix="/transactions",
    tags=["transactions"]
)

@router.post("/", response_model=schemas.Transaction)
def create_transaction(transaction: schemas.TransactionCreate, db: Session = Depends(database.get_db)):
    return transaction_crud.create_transaction(db=db, transaction=transaction)

@router.get("/", response_model=List[schemas.Transaction])
def read_transactions(skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    transactions = transaction_crud.get_transactions(db, skip=skip, limit=limit)
    return transactions

@router.get("/{transaction_id}", response_model=schemas.Transaction)
def read_transaction(transaction_id: int, db: Session = Depends(database.get_db)):
    db_transaction = transaction_crud.get_transaction(db, transaction_id=transaction_id)
    if db_transaction is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return db_transaction

@router.put("/{transaction_id}", response_model=schemas.Transaction)
def update_transaction(transaction_id: int, transaction: schemas.TransactionUpdate, db: Session = Depends(database.get_db)):
    db_transaction = transaction_crud.update_transaction(db, transaction_id=transaction_id, transaction=transaction)
    if db_transaction is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return db_transaction

@router.delete("/{transaction_id}", response_model=schemas.Transaction)
def delete_transaction(transaction_id: int, db: Session = Depends(database.get_db)):
    db_transaction = transaction_crud.delete_transaction(db, transaction_id=transaction_id)
    if db_transaction is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return db_transaction

@router.get("/account/{account_id}", response_model=List[schemas.Transaction])
def read_account_transactions(account_id: int, skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    transactions = transaction_crud.get_account_transactions(db, account_id=account_id, skip=skip, limit=limit)
    return transactions

@router.post("/transfer", response_model=schemas.Transaction)
def transfer_money(transfer: schemas.TransferCreate, db: Session = Depends(database.get_db)):
    return transaction_crud.transfer_money(db=db, transfer=transfer)
