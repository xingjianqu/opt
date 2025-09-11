# app/services/analysis_type_4.py
from typing import List, Dict, Optional
import pandas as pd
import numpy as np
from sqlalchemy import text

# 直接复用你在 type1 中写过的 pick_engines_by_sites
from app.services.analysis_type_1 import pick_engines_by_sites

FIXED_WAFER_TYPES = ["TIA", "PIC", "Laser", "PD", "PCBA", "DSP"]

def _nan_to_none(obj):
    """把 DataFrame / dict / list 中的 NaN 变成 None，防止 JSON 报错"""
    if isinstance(obj, pd.DataFrame):
        return obj.where(pd.notnull(obj), None)
    if isinstance(obj, list):
        return [ _nan_to_none(x) for x in obj ]
    if isinstance(obj, dict):
        return {k: _nan_to_none(v) for k,v in obj.items()}
    if isinstance(obj, float) and (pd.isna(obj) or np.isnan(obj)):
        return None
    return obj

# =============== 1) 散点：成对 (x,y) 点集 ===============
def generate_scatter_points(
    engines: List,
    *,
    start_date: str,
    end_date: str,
    part_no: str,
    x_station: str,
    x_item: str,
    y_station: str,
    y_item: str,
):
    """
    返回散点所需点集：[(x,y), ...]
    通过同一 SN/WorkOrder/CH 将 X/Y 两个参数值拼到同一行。
    """
    base_sql = f"""
        SELECT
            "PART_NO","SN","WorkOrder","CH","Station","ItemName","ItemVal"
        FROM analyze_prep
        WHERE "EndTime" BETWEEN :start AND :end
          AND "PART_NO" ILIKE :part_no
          AND (
                ("ItemName" = :x_item AND "Station" = :x_station)
             OR ("ItemName" = :y_item AND "Station" = :y_station)
          )
    """

    params = {
        "start": start_date,
        "end": end_date,
        "part_no": f"%{part_no}%",
        "x_item": x_item,
        "y_item": y_item,
        "x_station": x_station,
        "y_station": y_station,
    }

    frames = [pd.read_sql(text(base_sql), con=eng, params=params) for eng in engines]
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["PART_NO","SN","WorkOrder","CH","Station","ItemName","ItemVal"]
    )
    if df.empty:
        return {
            "x_name": x_item, "y_name": y_item,
            "points": [], "count": 0
        }

    df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce")

    # 透视到同一行（同一个样本的 X/Y）：
    pv = pd.pivot_table(
        df,
        index=["PART_NO","SN","WorkOrder","CH"],
        columns=["Station","ItemName"],
        values="ItemVal",
        aggfunc="mean"  # 有重复行时平均；也可以 first
    )

    # 取出两列： (x_station,x_item) 与 (y_station,y_item)
    # 可能某个组合不存在 => 列缺失需要兜底
    def safe_col(pv: pd.DataFrame, station: str, item: str):
        if (station, item) in pv.columns:
            return pv[(station, item)]
        # 不存在则生成 NaN 列
        return pd.Series([np.nan] * len(pv), index=pv.index)

    x_col = safe_col(pv, x_station, x_item)
    y_col = safe_col(pv, y_station, y_item)
    pair = pd.DataFrame({"x": x_col, "y": y_col}).dropna()

    # points: List[[x,y], ...]
    points = pair.apply(lambda r: [float(r["x"]), float(r["y"])], axis=1).tolist()
    return {
        "x_name": x_item,
        "y_name": y_item,
        "points": points,
        "count": len(points),
    }

# =============== 2) 明细表（与直方图一致：param_cols + 六个 WAFER 列） ===============
def generate_scatter_table(
    engines: List,
    *,
    start_date: str,
    end_date: str,
    part_no: str,
    x_station: str,
    x_item: str,
    y_station: str,
    y_item: str,
    limit: int = 2000,
):
    """
    返回 rows(list[dict]), param_cols([x_item, y_item])。
    将两种参数的 ItemVal 行转列，并且附带 6 个 WAFER 列（如可得）。
    """
    # 取出需要用于表格显示的字段（尽量与直方图一致）
    # 为了取 WAFER_*，这里把所有列捞出来
    base_sql = f"""
        SELECT
            "PART_NO","SN","WorkOrder","Station","Operator",
            "Temp","CH","ItemName","ItemVal","EndTime",
            "WAFER_TYPE","WAFER"
        FROM analyze_prep
        WHERE "EndTime" BETWEEN :start AND :end
          AND "PART_NO" ILIKE :part_no
          AND (
                ("ItemName" = :x_item AND "Station" = :x_station)
             OR ("ItemName" = :y_item AND "Station" = :y_station)
          )
    """
    params = {
        "start": start_date,
        "end": end_date,
        "part_no": f"%{part_no}%",
        "x_item": x_item,
        "y_item": y_item,
        "x_station": x_station,
        "y_station": y_station,
    }

    frames = [pd.read_sql(text(base_sql), con=eng, params=params) for eng in engines]
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["PART_NO","SN","WorkOrder","Station","Operator",
                 "Temp","CH","ItemName","ItemVal","EndTime","WAFER_TYPE","WAFER"]
    )
    if df.empty:
        return {"rows": [], "param_cols": [x_item, y_item]}

    df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce")

    # —— 行转列：把两种参数的值转到同一行 —— #
    # 1) 先做“参数”透视
    keys = ["PART_NO","SN","WorkOrder","Operator","Temp","CH","EndTime"]
    param_pv = pd.pivot_table(
        df,
        index=keys,
        columns="ItemName",
        values="ItemVal",
        aggfunc="mean"
    ).reset_index()

    # 柱名规范化：如果某参数没出现则补列
    if x_item not in param_pv.columns:
        param_pv[x_item] = np.nan
    if y_item not in param_pv.columns:
        param_pv[y_item] = np.nan

    # 2) 补一个“Station”列（与直方图一致）：优先写 X 因子工站
    param_pv["Station"] = x_station

    # 3) WAFER 六列：如果无数据则列也必须存在（全 None）
    #    这里按 keys 聚合，取每组第一条的 WAFER
    if df["WAFER"].notna().any() and df["WAFER_TYPE"].notna().any():
        wafer_pv = pd.pivot_table(
            df,
            index=keys,
            columns="WAFER_TYPE",
            values="WAFER",
            aggfunc="first"
        ).reset_index()
    else:
        wafer_pv = pd.DataFrame({**{k: [] for k in keys}})

    for t in FIXED_WAFER_TYPES:
        if t not in wafer_pv.columns:
            wafer_pv[t] = np.nan

    # 4) 合并 参数透视 + wafer 透视
    merged = pd.merge(param_pv, wafer_pv, on=keys, how="left", suffixes=("",""))

    # 列顺序：row_no, PART_NO, SN, WorkOrder, Station, Operator, (参数列2个), (WAFER 6列), Temp, CH, EndTime
    out_cols = (
        ["PART_NO","SN","WorkOrder","Station","Operator"]
        + [x_item, y_item]
        + FIXED_WAFER_TYPES
        + ["Temp","CH","EndTime"]
    )
    for c in out_cols:
        if c not in merged.columns:
            merged[c] = np.nan

    merged = merged[out_cols].copy()

    # 排序、row_no、限制条数
    merged = merged.sort_values(by=["EndTime","SN","CH"], ascending=[False, True, True])
    merged.insert(0, "row_no", range(1, len(merged) + 1))
    merged = merged.head(limit)

    merged = _nan_to_none(merged)
    rows = merged.to_dict(orient="records")
    return {"rows": rows, "param_cols": [x_item, y_item]}
