# app/routers/analysis_type3.py
from fastapi import APIRouter, Depends
from app.schemas.type3 import Type3Payload
from app.services.analysis_type_3 import (
    generate_histogram_data_multi,
    generate_histogram_table_multi,
)
from app.services.analysis_type_1 import pick_engines_by_sites, SessionLocal

router = APIRouter(prefix="/analysis/type3", tags=["analysis-type3"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/histogram-data")
def histogram_data(payload: Type3Payload, db=Depends(get_db)):
    engines = pick_engines_by_sites(payload.sites)
    data = generate_histogram_data_multi(
        engines=engines,
        factors=[{"station": f.station, "parameter_type": f.parameter_type} for f in payload.factors],
        start_date=payload.start_date,
        end_date=payload.end_date,
        part_no=payload.part_no,
        filter_outliers=payload.filter_outliers,
    )
    return data

@router.post("/table")
def table(payload: Type3Payload, db=Depends(get_db)):
    engines = pick_engines_by_sites(payload.sites)

    result = generate_histogram_table_multi(
        engines=engines,
        factors=[{"station": f.station, "parameter_type": f.parameter_type} for f in payload.factors],
        start_date=payload.start_date,
        end_date=payload.end_date,
        part_no=payload.part_no,
        limit=2000,
    )
    return {
        "rows": result.get("rows", []),
        "param_cols": result.get("param_cols", []),
    }
