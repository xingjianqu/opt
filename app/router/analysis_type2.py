# app/router/analysis_type2.py
from fastapi import APIRouter, Depends
from sqlalchemy import text
from typing import List
from app.schemas.type2 import Type2Payload
from app.services.analysis_type_1 import SessionLocal, pick_engines_by_sites
from app.services.analysis_type_2 import (
    generate_boxplot_data_multi,
    generate_table_multi,
)

router = APIRouter(prefix="/analysis/type2", tags=["analysis-type2"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/boxplot-data")
def boxplot_data(payload: Type2Payload, db=Depends(get_db)):
    engines = pick_engines_by_sites(payload.sites)
    # factors: List[{"station":..., "parameter_type":...}]
    factors = [{"station": f.station, "parameter_type": f.parameter_type} for f in payload.factors]
    data = generate_boxplot_data_multi(
        engines=engines,
        type_choice=payload.type_choice,
        factors=factors,
        start_date=payload.start_date,
        end_date=payload.end_date,
        part_no=payload.part_no,
        filter_outliers=payload.filter_outliers,
        workorders=payload.workorders,
        machines=payload.machines,
        channels=payload.channels,
        wafer_types=payload.wafer_types,
        temps=payload.temps,
    )
    return data

@router.post("/table")
def table(payload: Type2Payload, db=Depends(get_db)):
    engines = pick_engines_by_sites(payload.sites)
    factors = [{"station": f.station, "parameter_type": f.parameter_type} for f in payload.factors]
    rows, param_cols = generate_table_multi(
        engines=engines,
        factors=factors,
        start_date=payload.start_date,
        end_date=payload.end_date,
        part_no=payload.part_no,
        workorders=payload.workorders,
        machines=payload.machines,
        channels=payload.channels,
        wafer_types=payload.wafer_types,
        temps=payload.temps,
    )
    return {
        "rows": rows,           # 表格数据
        "param_cols": param_cols  # 透视出来的参数列顺序，供前端动态生成列
    }
