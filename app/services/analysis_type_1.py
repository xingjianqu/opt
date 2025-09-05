# app/services/analysis_type_1.py
import urllib.parse
from sqlalchemy import text
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import pandas as pd
from typing import Optional, List, Dict
import pprint
import io  # ← 新增：用于返回 PNG 二进制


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

# def _remove_outliers(df: pd.DataFrame, col: str) -> pd.DataFrame:
#     """基于 IQR 方法剔除异常值"""
#     q1 = df[col].quantile(0.25)
#     q3 = df[col].quantile(0.75)
#     iqr = q3 - q1
#     lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
#     return df[(df[col] >= lower) & (df[col] <= upper)]

# ① 函数签名：多一个 temps 可选筛选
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
    wafer_types: list[str] | None = None,     # 之前已加
    temps:      list[str] | None = None,      # ← 新增（温度多选）
):
    type_field = TYPE_FIELD_MAP.get(type_choice)
    if not type_field:
        raise ValueError(f"Invalid type_choice: {type_choice!r}")

    # 1) 基础 WHERE（必选项）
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

    # 2) 可选筛选：有值再追加 AND，并追加对应 params
    if workorders:
        where.append('"WorkOrder" = ANY(:workorders)')
        params["workorders"] = workorders
    if machines:
        where.append('"Host_Name" = ANY(:machines)')
        params["machines"] = machines
    if channels:
        where.append('"CH"::int = ANY(:channels)')
        params["channels"] = channels
    if wafer_types:
        where.append('"WAFER_TYPE" = ANY(:wafer_types)')
        params["wafer_types"] = wafer_types
    if temps:
        where.append('"Temp"::text = ANY(:temps)')
        params["temps"] = [str(t) for t in temps]

    # 3) 组装最终 SQL
    sql = f"""
        SELECT
            {type_field} AS type_category,
            "ItemVal","SpecMin","SpecMax","Temp"
        FROM analyze_prep
        WHERE {' AND '.join(where)}
    """


    df_list = [pd.read_sql(text(sql), con=eng, params=params) for eng in engines]
    df = pd.concat(df_list, ignore_index=True) if df_list else pd.DataFrame(
        columns=["type_category","ItemVal","SpecMin","SpecMax","Temp"]
    )

    # ③ 清洗
    df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce")
    df["SpecMin"] = pd.to_numeric(df["SpecMin"], errors="coerce")
    df["SpecMax"] = pd.to_numeric(df["SpecMax"], errors="coerce")
    df["Temp"]    = df["Temp"].astype(str)
    df = df.dropna(subset=["ItemVal"])

    # ④ 规格上下限的“取值逻辑”：优先用众数（mode），无则用中位数（稳健）
    def pick_spec(s: pd.Series) -> float | None:
        s = pd.to_numeric(s, errors="coerce").dropna()
        if s.empty: return None
        m = s.mode()
        return float(m.iloc[0]) if not m.empty else float(s.median())

    usl = pick_spec(df["SpecMax"])
    lsl = pick_spec(df["SpecMin"])

    # ⑤ CPK（临时公式）：min((USL-μ)/(3σ), (μ-LSL)/(3σ))，规格缺失或 σ=0 则 None
    def calc_cpk(mean: float, std: float, lsl_: float | None, usl_: float | None) -> float | None:
        if std is None or std <= 0 or lsl_ is None or usl_ is None:
            return None
        return float(min((usl_ - mean) / (3*std), (mean - lsl_) / (3*std)))

    # ⑥ 无数据直接返回空壳
    if df.empty:
        return {
            "parameter_type": parameter_type, "x_field": type_choice,
            "categories": [], "raw": [], "stats": [],
            "spec": {"usl": usl, "lsl": lsl},
            "global": {"mean": None, "std": None, "cpk": None, "count": 0},
            "points_by_temp": {}
        }

    # ⑦ 每类的 raw & stats（含 cpk）
    categories = sorted(df["type_category"].dropna().astype(str).unique())
    raw, stats = [], []
    for cat in categories:
        arr = df.loc[df["type_category"].astype(str) == cat, "ItemVal"].astype(float).tolist()
        s   = pd.Series(arr)
        mean, std = float(s.mean()), float(s.std(ddof=1)) if s.count() > 1 else 0.0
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

    # ⑧ 全局统计（右侧显示）
    g_mean = float(df["ItemVal"].mean())
    g_std  = float(df["ItemVal"].std(ddof=1)) if len(df) > 1 else 0.0
    g_cpk  = calc_cpk(g_mean, g_std, lsl, usl)

    # ⑨ 温度散点：每个温度一条散点序列，点坐标为 [xIndex, y]
    points_by_temp: dict[str, list[list[float]]] = {}
    for i, cat in enumerate(categories):
        sub = df[df["type_category"].astype(str) == cat]
        for t, grp in sub.groupby("Temp"):
            pts = [[i, float(v)] for v in grp["ItemVal"].tolist()]
            points_by_temp.setdefault(str(t), []).extend(pts)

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


