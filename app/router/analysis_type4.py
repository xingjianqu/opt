# app/routers/analysis_type4.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.schemas.type4 import Type4Payload
from app.services.analysis_type_1 import SessionLocal, pick_engines_by_sites
from app.services.analysis_type_4 import (
    generate_scatter_points, generate_scatter_table
)

router = APIRouter(prefix="/analysis/type4", tags=["analysis-type4"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/scatter-data")
def scatter_data(payload: Type4Payload, db: Session = Depends(get_db)):
    engines = pick_engines_by_sites(payload.sites)
    x = payload.factors[0]
    y = payload.factors[1]
    data = generate_scatter_points(
        engines=engines,
        start_date=payload.start_date,
        end_date=payload.end_date,
        part_no=payload.part_no,
        x_station=x.station,
        x_item=x.parameter_type,
        y_station=y.station,
        y_item=y.parameter_type,
    )
    return data

@router.post("/table")
def table(payload: Type4Payload, db: Session = Depends(get_db)):
    engines = pick_engines_by_sites(payload.sites)
    x = payload.factors[0]
    y = payload.factors[1]
    data = generate_scatter_table(
        engines=engines,
        start_date=payload.start_date,
        end_date=payload.end_date,
        part_no=payload.part_no,
        x_station=x.station,
        x_item=x.parameter_type,
        y_station=y.station,
        y_item=y.parameter_type,
        limit=2000,
    )
    return data
