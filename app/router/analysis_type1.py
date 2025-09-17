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
        temps=payload.temps,
        operators=payload.operators,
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
@router.post("/table")
# app/routers/analysis_type1.py
@router.post("/table")
def table(payload: Type1Payload):
    db = SessionLocal()
    try:
        wafer_types = ['TIA', 'PIC', 'Laser', 'PD', 'PCBA', 'DSP']

        base_sql = """
            SELECT
                "PART_NO","SN","WorkOrder","Station","Operator",
                "Temp","CH","ItemName","ItemVal","EndTime",
                "WAFER_TYPE","WAFER"
            FROM analyze_prep
            WHERE "ItemName" = :item_name
              AND "EndTime" BETWEEN :start AND :end
              AND "Station" = :station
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
        if payload.workorders:
            base_sql += ' AND "WorkOrder" = ANY(:workorders)'; params["workorders"] = payload.workorders
        if payload.machines:
            base_sql += ' AND "Host_Name" = ANY(:machines)'; params["machines"] = payload.machines
        if payload.channels:
            base_sql += ' AND "CH"::int = ANY(:channels)'; params["channels"] = payload.channels
        if payload.wafer_types:
            base_sql += ' AND "WAFER_TYPE" = ANY(:wafer_types)'; params["wafer_types"] = payload.wafer_types
        if payload.operators:  # 人员过滤
            base_sql += ' AND "Operator" = ANY(:operators)'; params["operators"] = payload.operators

        # —— 选温度→取规格：3 取中间；2 取较低；1 取该温 —— #
        def choose_temp_for_spec(tlist):
            if not tlist: return None
            uniq = sorted({float(str(t)) for t in tlist})
            if len(uniq) == 3: return f"{sorted(uniq)[1]:.3f}"
            if len(uniq) == 2: return f"{min(uniq):.3f}"
            if len(uniq) == 1: return f"{uniq[0]:.3f}"
            return None

        chosen_temp = choose_temp_for_spec(payload.temps)

        # 先单独查该温度（或全量）下的规格，用“众数优先、否则中位数”的方式得到 lsl/usl
        lsl = usl = None
        try:
            spec_where = """
                "ItemName" = :item_name AND
                "Station"  = :station  AND
                "EndTime" BETWEEN :start AND :end
                {temp_clause}
                {part_clause}
            """.format(
                temp_clause = 'AND "Temp"::text = :temp' if chosen_temp else "",
                part_clause = 'AND "PART_NO" ILIKE :part_no' if payload.part_no else ""
            )
            spec_sql = text(f'SELECT "SpecMin","SpecMax" FROM analyze_prep WHERE {spec_where} AND ("SpecMin" IS NOT NULL OR "SpecMax" IS NOT NULL) LIMIT 2000')
            spec_params = {
                "item_name": payload.parameter_type,
                "station": payload.station,
                "start": payload.start_date,
                "end": payload.end_date,
            }
            if chosen_temp: spec_params["temp"] = chosen_temp
            if payload.part_no: spec_params["part_no"] = f"%{payload.part_no}%"
            rows = db.execute(spec_sql, spec_params).mappings().all()
            if rows:
                import statistics
                mins = [r["SpecMin"] for r in rows if r["SpecMin"] is not None]
                maxs = [r["SpecMax"] for r in rows if r["SpecMax"] is not None]
                def pick(arr):
                    if not arr: return None
                    try:
                        return statistics.mode(arr)
                    except statistics.StatisticsError:
                        return statistics.median(arr)
                lsl = pick(mins); usl = pick(maxs)
        except Exception:
            pass

        # 若启用过滤且有任何一条界限，则把值域条件挂到 base_sql
        if payload.filter_outliers and (lsl is not None or usl is not None):
            base_sql += ' AND ( (:lsl IS NULL OR "ItemVal" >= :lsl) AND (:usl IS NULL OR "ItemVal" <= :usl) )'
            params["lsl"] = lsl
            params["usl"] = usl

        # —— 透视 WAFER_TYPE → 列 —— #
        pivot_cols = ",\n                ".join(
            [f'MAX(CASE WHEN b."WAFER_TYPE" = \'{t}\' THEN b."WAFER" END) AS "{t}"' for t in wafer_types]
        )
        sql = f"""
            WITH base AS ( {base_sql} ),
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
class PartNoQuery(BaseModel):
    part_no: str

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


@router.post("/meta/partnos")
def meta_partnos(p: PartNoQuery, db=Depends(get_db)):
    kw = (p.part_no or "").strip()
    if not kw:
        return []

    sql = """
        SELECT DISTINCT "PART_NO"
        FROM analyze_prep
        WHERE "PART_NO" ILIKE :kw
          AND ( "PART_NO" LIKE '260%%' OR "PART_NO" LIKE '262%%' OR "PART_NO" LIKE '280%%' )
        ORDER BY "PART_NO"
        LIMIT 20
    """
    params = {
        "kw": f"%{kw}%",
    }
    rows = db.execute(text(sql), params).scalars().all()
    return rows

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
    """
    params = {
        "start": p.start_date, "end": p.end_date,
        "part_no": f"%{p.part_no}%" if p.part_no else None,
        "workorders": p.workorders or [], "wos_is_null": not bool(p.workorders),
    }
    return db.execute(text(sql), params).scalars().all()

@router.post("/meta/operators")
def meta_operators(p: MetaQuery, db=Depends(get_db)):
    sql = """
        SELECT DISTINCT "Operator"
        FROM analyze_prep
        WHERE "EndTime" BETWEEN :start AND :end
          AND ( :part_no IS NULL OR "PART_NO" ILIKE :part_no )
          AND ( :station IS NULL OR "Station" = :station )
        ORDER BY "Operator"
        LIMIT 200
    """
    params = {
        "start": p.start_date,
        "end": p.end_date,
        "part_no": f"%{p.part_no}%" if p.part_no else None,
        "station": p.station if p.station else None,
    }
    return db.execute(text(sql), params).scalars().all()