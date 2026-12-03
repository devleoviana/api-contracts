from fastapi import Depends, FastAPI, HTTPException , Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from datetime import date, timedelta

import models
from database import Base, engine, get_db
from schemas import UpdateContract , CreateContract, ContractResponse

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Contracts API")

def search_or_404(contract_id: int, db: Session) -> models.Contract:
    contract = db.get(models.Contract, contract_id)
    if contract is None:
        raise HTTPException(status_code=404, detail="Contract not found!")
    return contract

def number_exists(number: str, db: Session) -> bool:
    consultation = select(models.Contract).where(models.Contract.number == number)
    return db.scalar(consultation) is not None

@app.get("/")
def raiz():
    return {"message": "Contracts API working"}

@app.post("/contracts", response_model=ContractResponse, status_code=201)
def create_contract(data: CreateContract, db: Session = Depends(get_db)):
    if number_exists(data.number, db):
        raise HTTPException(status_code=409, detail="A contract with this number already exists.")

    values = data.model_dump()
    values["status"] = data.status.value
    contract = models.Contract(**values)

    db.add(contract)
    db.commit()
    db.refresh(contract)
    return contract

@app.get("/contracts", response_model=list[ContractResponse])
def list_contracts(db: Session = Depends(get_db)):
    return db.scalars(select(models.Contract)).all()

@app.get("/contracts/expiring", response_model=list[ContractResponse])
def list_expiring_contracts(
    days: int = Query(default=30, ge=1, le=365), db: Session = Depends(get_db)
):
    today = date.today()
    limit = today + timedelta(days=days)

    query = (
        select(models.Contract)
        .where(models.Contract.status == "active")
        .where(models.Contract.expiration_date >= today)
        .where(models.Contract.expiration_date <= limit)
        .order_by(models.Contract.expiration_date)
    )
    return db.scalars(query).all()

@app.get("/contracts/{contract_id}", response_model=ContractResponse)
def consult_contract(contract_id: int, db: Session = Depends(get_db)):
    return search_or_404(contract_id, db)

@app.patch("/contracts/{contract_id}", response_model=ContractResponse)
def update_contract(
    contract_id: int, data: UpdateContract, db: Session = Depends(get_db)
):
    contract = search_or_404(contract_id, db)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)

    if "status" in changes:
        changes["status"] = changes["status"].value

    new_number = changes.get("number")
    if new_number and new_number != contract.number and number_exists(new_number, db):
        raise HTTPException(status_code=409, detail="A contract with this number already exists.")
    
    start = changes.get("start_date", contract.start_date)
    expiration = changes.get("expiration_date", contract.expiration_date)
    if expiration < start:
        raise HTTPException(
            status_code=422, detail="expiration_date cannot be earlier than start_date"
        )

    for field, value in changes.items():
        setattr(contract, field, value)

    db.commit()
    db.refresh(contract)
    return contract

@app.delete("/contracts/{contract_id}", status_code=204)
def delete_contract(contract_id: int, db: Session = Depends(get_db)):
    contract = search_or_404(contract_id, db)
    db.delete(contract)
    db.commit()