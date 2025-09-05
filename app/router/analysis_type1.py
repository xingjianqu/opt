from fastapi import APIRouter, Response, Depends
from sqlalchemy import text
from app.schemas.type1 import Type1Payload
from app.services.analysis_type_1 import (
    SessionLocal, engine_suzhou, generate_boxplot_data,pick_engines_by_sites
)
from typing import Optional, List
from pydantic import BaseModel

router = APIRouter(prefix="/analysis/type1", tags=["analysis-type1"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/boxplot-data")
def boxplot_data(payload: Type1Payload, db=Depends(get_db)):
    # 1) 厂区 → 选择引擎（多选就多引擎）
    engines = pick_engines_by_sites(payload.sites)

    # 2) 取数据
    data = generate_boxplot_data(
        engines=engines,
        type_choice=payload.type_choice,
        parameter_type=payload.parameter_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        part_no=payload.part_no,
        filter_outliers=payload.filter_outliers,
        station=payload.station,
        workorders=payload.workorders,
        machines=payload.machines,
        channels=payload.channels,
        wafer_types=payload.wafer_types,
        temps=payload.temps,  # ← 新增
    )
    return data
# @router.post("/boxplot", response_class=Response)
# def boxplot(payload: Type1Payload):
#     """返回 PNG 图片（与前端 axios {responseType:'blob'} 对应）"""
#     db = SessionLocal()
#     try:
#         img = generate_boxplot(
#             db_session=db,
#             engine=engine_pg,
#             type_choice=payload.type_choice,
#             parameter_type=payload.parameter_type,
#             start_date=payload.start_date,
#             end_date=payload.end_date,
#             part_no=payload.part_no,
#             filter_outliers=payload.filter_outliers,
#         )
#         return Response(content=img, media_type="image/png")
#     finally:
#         db.close()

@router.post("/table")
def table(payload: Type1Payload):
    db = SessionLocal()
    try:
        # 固定 6 列（不存在则为 NULL）
        wafer_types = ['TIA', 'PIC', 'Laser', 'PD', 'PCBA', 'DSP']

        base_sql = """
            SELECT
                "PART_NO","SN","WorkOrder","Station","Operator",
                "Temp","CH","ItemName","ItemVal","EndTime",
                "WAFER_TYPE","WAFER"
            FROM analyze_prep
            WHERE "ItemName" = :item_name
              AND "EndTime" BETWEEN :start AND :end
              AND "Station" = :station                          -- ★ 工站必选
        """
        params = {
            "item_name": payload.parameter_type,
            "start": payload.start_date,
            "end": payload.end_date,
            "station": payload.station,
        }
        if payload.part_no:
            base_sql += ' AND "PART_NO" ILIKE :part_no'
            params["part_no"] = f"%{payload.part_no}%"

        # 工单 / 机台 / 通道（如果前端选择了才生效）
        if payload.workorders:
            base_sql += ' AND "WorkOrder" = ANY(:workorders)'
            params["workorders"] = payload.workorders
        if payload.machines:
            base_sql += ' AND "Host_Name" = ANY(:machines)'
            params["machines"] = payload.machines
        if payload.channels:
            base_sql += ' AND "CH"::int = ANY(:channels)'
            params["channels"] = payload.channels

        if payload.wafer_types:
            base_sql += ' AND "WAFER_TYPE" = ANY(:wafer_types)'
            params["wafer_types"] = payload.wafer_types

        # —— 透视：将 WAFER_TYPE → 列；WAFER → 值（使用 MAX 聚合）——
        pivot_cols = ",\n                ".join(
            [f'MAX(CASE WHEN b."WAFER_TYPE" = \'{t}\' THEN b."WAFER" END) AS "{t}"' for t in wafer_types]
        )

        sql = f"""
            WITH base AS (
                {base_sql}
            ),
            pivoted AS (
                SELECT
                    b."PART_NO", b."SN", b."WorkOrder", b."Station", b."Operator",
                    {pivot_cols},
                    b."Temp", b."CH", b."ItemName", b."ItemVal", b."EndTime"
                FROM base b
                GROUP BY
                    b."PART_NO", b."SN", b."WorkOrder", b."Station", b."Operator",
                    b."Temp", b."CH", b."ItemName", b."ItemVal", b."EndTime"
            )
            SELECT
                ROW_NUMBER() OVER (ORDER BY "EndTime" DESC, "SN", "CH") AS "row_no",
                "PART_NO","SN","WorkOrder","Station","Operator",
                {", ".join([f'"{t}"' for t in wafer_types])},
                "Temp","CH","ItemName","ItemVal","EndTime"
            FROM pivoted
            ORDER BY "EndTime" DESC
            LIMIT 2000
        """

        rows = db.execute(text(sql), params).mappings().all()
        return rows
    finally:
        db.close()


class MetaQuery(BaseModel):
    part_no: Optional[str] = None        # 物料号（手工输入+模糊）
    start_date: str
    end_date: str
    sites: Optional[List[str]] = None    # 厂区多选
    station: Optional[str] = None        # 仅 params-by-station 用
    workorders: Optional[List[str]] = [] # 仅 machines 用

# 工具函数：拿一个 DB 会话


# --------- 1) 工站列表（按物料号/时间/厂区过滤） ----------
@router.post("/meta/stations")
def meta_stations(p: MetaQuery, db=Depends(get_db)):
    sql = """
        SELECT DISTINCT "Station"
        FROM analyze_prep
        WHERE "EndTime" BETWEEN :start AND :end
          AND ( :part_no IS NULL OR "PART_NO" ILIKE :part_no )
          AND ( "PART_NO" LIKE '260%%' OR "PART_NO" LIKE '262%%' OR "PART_NO" LIKE '280%%' )
        ORDER BY "Station"
    """
    # AND(: sites_is_null OR "Site" = ANY(:sites) )
    params = {
        "start": p.start_date, "end": p.end_date,
        "part_no": f"%{p.part_no}%" if p.part_no else None,
    }
    # "sites": p.sites or [], "sites_is_null": not bool(p.sites),
    return db.execute(text(sql), params).scalars().all()

# --------- 2) 参数类型（按工站 + 物料号/时间/厂区） ----------
@router.post("/meta/params-by-station")
def meta_params_by_station(p: MetaQuery, db=Depends(get_db)):
    if not p.station:
        return []
    sql = """
        SELECT DISTINCT "ItemName"
        FROM analyze_prep
        WHERE "EndTime" BETWEEN :start AND :end
          AND "Station" = :station
          AND ( :part_no IS NULL OR "PART_NO" ILIKE :part_no )
          AND ( "PART_NO" LIKE '260%%' OR "PART_NO" LIKE '262%%' OR "PART_NO" LIKE '280%%' )
        ORDER BY "ItemName"
    """
    params = {
        "start": p.start_date, "end": p.end_date,
        "station": p.station,
        "part_no": f"%{p.part_no}%" if p.part_no else None,
    }
    return db.execute(text(sql), params).scalars().all()

# --------- 3) 工单列表（按物料号/时间/厂区） ----------
@router.post("/meta/workorders")
def meta_workorders(p: MetaQuery, db=Depends(get_db)):
    sql = """
        SELECT DISTINCT "WorkOrder"
        FROM analyze_prep
        WHERE "EndTime" BETWEEN :start AND :end
          AND ( :part_no IS NULL OR "PART_NO" ILIKE :part_no )
          AND ( "PART_NO" LIKE '260%%' OR "PART_NO" LIKE '262%%' OR "PART_NO" LIKE '280%%' )
        ORDER BY "WorkOrder" DESC
        LIMIT 10
    """
    params = {
        "start": p.start_date, "end": p.end_date,
        "part_no": f"%{p.part_no}%" if p.part_no else None,
    }
    return db.execute(text(sql), params).scalars().all()

# --------- 4) 机台列表（字段名为 Host_Name；按物料/时间/厂区/工单过滤） ----------
@router.post("/meta/machines")
def meta_machines(p: MetaQuery, db=Depends(get_db)):
    sql = """
        SELECT DISTINCT "Host_Name"
        FROM analyze_prep
        WHERE "EndTime" BETWEEN :start AND :end
          AND ( :part_no IS NULL OR "PART_NO" ILIKE :part_no )
          AND ( :wos_is_null OR "WorkOrder" = ANY(:workorders) )
          AND ( "PART_NO" LIKE '260%%' OR "PART_NO" LIKE '262%%' OR "PART_NO" LIKE '280%%' )
        ORDER BY "Host_Name"
        LIMIT 10
    """
    params = {
        "start": p.start_date, "end": p.end_date,
        "part_no": f"%{p.part_no}%" if p.part_no else None,
        "workorders": p.workorders or [], "wos_is_null": not bool(p.workorders),
    }
    return db.execute(text(sql), params).scalars().all()