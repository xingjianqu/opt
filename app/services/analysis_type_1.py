# app/services/analysis_type_1.py
import urllib.parse
from sqlalchemy import text
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import pandas as pd
from typing import Optional, List, Dict
import numpy as np

user = 'wedata_it.szos_lei.ren'
password = 'Wedata@2024'
host = '10.165.2.70'
port = 11345
db   = 'dm_td'

pwd_quoted = urllib.parse.quote_plus(password)  # 会把 '@' 转成 '%40'
uri = f"postgresql+psycopg2://{user}:{pwd_quoted}@{host}:{port}/{db}"
engine_suzhou = create_engine(uri)

# ★ 其余库自行填写（示例暂时复用苏州库方便联调）
engine_taiguo  = engine_suzhou
engine_tongling = engine_suzhou
engine_taiwan  = engine_suzhou

ENGINE_MAP: Dict[str, any] = {
    "苏州": engine_suzhou,
    "泰国": engine_taiguo,
    "铜陵": engine_tongling,
    "台湾": engine_taiwan,
}

def pick_engines_by_sites(sites: Optional[List[str]]) -> List[any]:
    """按厂区选择引擎；空则默认苏州"""
    if not sites:
        return [engine_suzhou]
    engines = []
    for s in sites:
        eng = ENGINE_MAP.get(s)
        if eng is not None:
            engines.append(eng)
    return engines or [engine_suzhou]
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine_suzhou,
)
session = SessionLocal()

# 映射输入 “类型” 字符串 1–7 到数据库表中的实际字段名
TYPE_FIELD_MAP = {
    "机台":   '"Host_Name"',
    "工单": '"WorkOrder"',
    "人员": '"Operator"',
    "通道":   '"CH"',
    "日期": '"EndTime"',
    "wafer": '"WAFER"',
    "Fiber":  '"FiberNo"',
}



# app/services/analysis_type_1.py
def generate_boxplot_data(
    engines: list,
    type_choice: str,
    parameter_type: str,
    start_date: str,
    end_date: str,
    *,
    part_no: str,
    station: str,
    filter_outliers: bool = False,
    workorders: list[str] | None = None,
    machines:  list[str] | None = None,
    channels:  list[int]  | None = None,
    wafer_types: list[str] | None = None,
    temps:      list[str] | None = None,
    operators:  list[str] | None = None,
):
    # ① 横轴：日期按天聚合
    if type_choice == "日期":
        type_expr = 'CAST(date_trunc(\'day\',"EndTime") AS date)'
    else:
        type_field = TYPE_FIELD_MAP.get(type_choice)
        if not type_field:
            raise ValueError(f"Invalid type_choice: {type_choice!r}")
        type_expr = type_field

    # ② WHERE
    where = [
        'TRIM("ItemName") ILIKE TRIM(:parameter_type)',
        '"EndTime" BETWEEN :start_date AND :end_date',
        'TRIM("Station")  ILIKE TRIM(:station)',
        '"PART_NO" ILIKE :part_no',
    ]
    params = {
        "parameter_type": parameter_type,
        "start_date": start_date,
        "end_date": end_date,
        "station": station,
        "part_no": f"%{part_no}%",
    }
    if workorders:
        where.append('"WorkOrder" = ANY(:workorders)'); params["workorders"] = workorders
    if machines:
        where.append('"Host_Name" = ANY(:machines)'); params["machines"] = machines
    if channels:
        where.append('"CH"::int = ANY(:channels)'); params["channels"] = channels
    if wafer_types:
        where.append('"WAFER_TYPE" = ANY(:wafer_types)'); params["wafer_types"] = wafer_types
    if temps:
        where.append('"Temp"::text = ANY(:temps)'); params["temps"] = [str(t) for t in temps]
    if operators:
        where.append('"Operator" = ANY(:operators)'); params["operators"] = operators

    sql = f"""
        SELECT {type_expr} AS type_category,
               "ItemVal","SpecMin","SpecMax","Temp"
        FROM analyze_prep
        WHERE {' AND '.join(where)}
    """

    # ③ 装载
    df_list = [pd.read_sql(text(sql), con=eng, params=params) for eng in engines]
    df = pd.concat(df_list, ignore_index=True) if df_list else pd.DataFrame(
        columns=["type_category","ItemVal","SpecMin","SpecMax","Temp"]
    )
    df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce")
    df["SpecMin"] = pd.to_numeric(df["SpecMin"], errors="coerce")
    df["SpecMax"] = pd.to_numeric(df["SpecMax"], errors="coerce")
    df["Temp"]    = df["Temp"].astype(str)
    df = df.dropna(subset=["ItemVal"])

    # ④ 选温度→取规格：3 取中间；2 取较低；1 取该温；无则用全量
    def choose_temp_for_spec(tlist: list[str] | None) -> str | None:
        if not tlist:
            return None
        uniq = sorted({float(str(t)) for t in tlist})
        if len(uniq) == 3:
            return f"{sorted(uniq)[1]:.3f}"
        if len(uniq) == 2:
            return f"{min(uniq):.3f}"
        if len(uniq) == 1:
            return f"{uniq[0]:.3f}"
        return None

    chosen_temp = choose_temp_for_spec(temps)
    scope = df[df["Temp"] == chosen_temp] if chosen_temp else df

    # —— 关键：含 ±inf 时，不计算 USL/LSL/CPK ——
    has_pos_inf_max = np.isposinf(scope["SpecMax"].to_numpy(dtype=float)).any() if "SpecMax" in scope.columns else False
    has_neg_inf_min = np.isneginf(scope["SpecMin"].to_numpy(dtype=float)).any() if "SpecMin" in scope.columns else False

    def pick_spec_finite(series: pd.Series) -> float | None:
        # 只取有限值（过滤 NaN / ±inf）
        s = pd.to_numeric(series, errors="coerce")
        s = s[np.isfinite(s)]
        if s.empty:
            return None
        m = s.mode()
        return float(m.iloc[0]) if not m.empty else float(s.median())

    if has_pos_inf_max or has_neg_inf_min:
        # 任一命中：不返回规格上下限
        usl = None
        lsl = None
    else:
        usl = pick_spec_finite(scope["SpecMax"])
        lsl = pick_spec_finite(scope["SpecMin"])

    # ⑤ 可选：按规格上下限过滤原始值
    if filter_outliers and (usl is not None or lsl is not None):
        if lsl is not None: df = df[df["ItemVal"] >= lsl]
        if usl is not None: df = df[df["ItemVal"] <= usl]

    if df.empty:
        return {
            "parameter_type": parameter_type, "x_field": type_choice,
            "categories": [], "raw": [], "stats": [],
            "spec": {"usl": usl, "lsl": lsl},
            "global": {"mean": None, "std": None, "cpk": None, "count": 0},
            "points_by_temp": {}
        }

    # ⑥ 统计
    def calc_cpk(mean: float, std: float, lsl_: float | None, usl_: float | None) -> float | None:
        if std is None or std <= 0 or lsl_ is None or usl_ is None:
            return None
        return float(min((usl_ - mean) / (3*std), (mean - lsl_) / (3*std)))

    categories = sorted(df["type_category"].dropna().astype(str).unique())
    raw, stats = [], []
    for cat in categories:
        arr = df.loc[df["type_category"].astype(str) == cat, "ItemVal"].astype(float).tolist()
        s   = pd.Series(arr)
        mean = float(s.mean()); std = float(s.std(ddof=1)) if s.count() > 1 else 0.0
        stats.append({
            "category": cat,
            "count": int(s.count()),
            "min": float(s.min()),
            "q1": float(s.quantile(0.25)),
            "median": float(s.median()),
            "q3": float(s.quantile(0.75)),
            "max": float(s.max()),
            "mean": mean,
            "std": std,
            "cpk": calc_cpk(mean, std, lsl, usl)
        })
        raw.append(arr)

    g_mean = float(df["ItemVal"].mean())
    g_std  = float(df["ItemVal"].std(ddof=1)) if len(df) > 1 else 0.0
    g_cpk  = calc_cpk(g_mean, g_std, lsl, usl)

    # ⑦ 温度散点（已是过滤后的 df）
    points_by_temp: dict[str, list[list[float]]] = {}
    for i, cat in enumerate(categories):
        sub = df[df["type_category"].astype(str) == cat]
        for t, grp in sub.groupby("Temp"):
            pts = [[i, float(v)] for v in grp["ItemVal"].tolist()]
            points_by_temp.setdefault(str(t), []).extend(pts)
    print(usl,lsl)
    return {
        "parameter_type": parameter_type,
        "x_field": type_choice,
        "categories": categories,
        "raw": raw,
        "stats": stats,
        "spec": {"usl": usl, "lsl": lsl},
        "global": {"mean": g_mean, "std": g_std, "cpk": g_cpk, "count": int(len(df))},
        "points_by_temp": points_by_temp
    }





# test = generate_boxplot_data(engines=[engine_suzhou], type_choice="人员",parameter_type="Idark",
#                              start_date="2025-01-01 00:00:00",end_date="2025-01-05 00:00:00",
#                              part_no="280",station="TRX_Test",temps=["0.000","25.000","55.000"])
# print(test)


