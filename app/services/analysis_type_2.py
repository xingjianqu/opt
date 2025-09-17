# app/services/analysis_type_2.py
from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sqlalchemy import text

# 复用：选库/字段映射等
from app.schemas.type2 import MultiFactorPayload, FactorSpec
from app.services import analysis_type_1 as base

logger = logging.getLogger(__name__)


# ============== 与 type1 对齐的小工具 ==============

def _group_expr(type_choice: str) -> str:
    # 日期按天；其它从 TYPE_FIELD_MAP 取
    if type_choice == "日期":
        return "CAST(date_trunc('day', \"EndTime\") AS date)"
    field = getattr(base, "TYPE_FIELD_MAP", {}).get(type_choice)
    if not field:
        raise ValueError(f"Invalid type_choice: {type_choice!r}")
    return field


def _build_where_for_factor(f: FactorSpec, payload: MultiFactorPayload) -> tuple[list[str], dict]:
    where: list[str] = [
        'TRIM("ItemName") ILIKE TRIM(:parameter_type)',
        '"EndTime" BETWEEN :start_date AND :end_date',
        'TRIM("Station")  ILIKE TRIM(:station)',
        '"PART_NO" ILIKE :part_no',
    ]
    params: dict = {
        "parameter_type": f.parameter_type,
        "start_date": payload.start_date,
        "end_date": payload.end_date,
        "station": f.station,
        "part_no": f"%{payload.part_no}%",
    }
    if payload.workorders:
        where.append('"WorkOrder" = ANY(:workorders)'); params["workorders"] = payload.workorders
    if payload.machines:
        where.append('"Host_Name" = ANY(:machines)'); params["machines"] = payload.machines
    if payload.channels:
        where.append('"CH"::int = ANY(:channels)'); params["channels"] = payload.channels
    if payload.wafer_types:
        where.append('"WAFER_TYPE" = ANY(:wafer_types)'); params["wafer_types"] = payload.wafer_types
    if payload.temps:
        where.append('"Temp"::text = ANY(:temps)'); params["temps"] = [str(t) for t in payload.temps]
    if payload.operators:
        where.append('"Operator" = ANY(:operators)'); params["operators"] = payload.operators
    return where, params


def _five_number_and_mean(arr: np.ndarray) -> tuple[list[float], float]:
    if arr.size == 0:
        return [np.nan]*5, np.nan
    a = np.sort(arr[~np.isnan(arr)])
    if a.size == 0:
        return [np.nan]*5, np.nan
    try:
        q1 = np.quantile(a, 0.25, method="midpoint")
        q3 = np.quantile(a, 0.75, method="midpoint")
    except TypeError:
        q1 = np.percentile(a, 25)
        q3 = np.percentile(a, 75)
    n = a.size
    med = float(a[n//2]) if n % 2 == 1 else float((a[n//2-1] + a[n//2]) / 2.0)
    return [float(a[0]), float(q1), float(med), float(q3), float(a[-1])], float(np.mean(a))


def _choose_temp_for_spec(temps: list[str] | None) -> str | None:
    if not temps:
        return None
    uniq = sorted({str(t) for t in temps})
    if len(uniq) >= 3: return uniq[1]
    if len(uniq) == 2: return min(uniq)
    if len(uniq) == 1: return uniq[0]
    return None


def _maybe_filter_outliers(df: pd.DataFrame, temps: list[str] | None, enable: bool) -> pd.DataFrame:
    if not enable or df.empty:
        return df
    chosen = _choose_temp_for_spec(temps)
    scope = df[df["Temp"].astype(str) == chosen] if chosen else df

    smax = pd.to_numeric(scope.get("SpecMax"), errors="coerce")
    smin = pd.to_numeric(scope.get("SpecMin"), errors="coerce")
    if np.isposinf(smax.to_numpy(dtype=float)).any() or np.isneginf(smin.to_numpy(dtype=float)).any():
        return df

    def _finite_mode(series: pd.Series) -> float | None:
        s = pd.to_numeric(series, errors="coerce")
        s = s[np.isfinite(s)]
        if s.empty: return None
        m = s.mode(dropna=True)
        return float(m.iloc[0]) if not m.empty else float(s.mean())

    USL = _finite_mode(scope.get("SpecMax"))
    LSL = _finite_mode(scope.get("SpecMin"))
    if USL is None and LSL is None:
        return df

    vals = pd.to_numeric(df["ItemVal"], errors="coerce")
    mask = pd.Series(True, index=df.index)
    if LSL is not None: mask &= vals >= LSL
    if USL is not None: mask &= vals <= USL
    return df[mask]


# ====================== 多因子：箱型图 ======================

def generate_multi_boxplot_data(payload: MultiFactorPayload) -> Dict[str, Any]:
    engines = base.pick_engines_by_sites(payload.sites)
    type_expr = _group_expr(payload.type_choice)

    factor_dfs: list[pd.DataFrame] = []
    all_cats: set = set()

    for f in payload.factors:
        where, params = _build_where_for_factor(f, payload)
        sql = f"""
            SELECT {type_expr} AS type_category,
                   "ItemVal","SpecMin","SpecMax","Temp"
            FROM analyze_prep
            WHERE {' AND '.join(where)}
        """
        df_list = [pd.read_sql(text(sql), con=eng, params=params) for eng in engines]
        df = pd.concat(df_list, ignore_index=True) if df_list else pd.DataFrame(
            columns=["type_category","ItemVal","SpecMin","SpecMax","Temp"]
        )
        df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce")
        df["SpecMin"] = pd.to_numeric(df.get("SpecMin"), errors="coerce")
        df["SpecMax"] = pd.to_numeric(df.get("SpecMax"), errors="coerce")
        df["Temp"]    = df.get("Temp").astype(str)
        df = df.dropna(subset=["ItemVal"])

        df = _maybe_filter_outliers(df, payload.temps, payload.filter_outliers)

        factor_dfs.append(df)
        if not df.empty:
            all_cats.update(df["type_category"].unique().tolist())

    categories = sorted(list(all_cats), key=lambda x: str(x))
    series: list[dict] = []
    cat_index = {c: i for i, c in enumerate(categories)}

    for f, df in zip(payload.factors, factor_dfs):
        by_cat = {c: [] for c in categories}
        for _, r in df.iterrows():
            c = r["type_category"]
            if c in by_cat:
                by_cat[c].append(float(r["ItemVal"]))

        boxes, means = [], []
        for c in categories:
            arr = np.array(by_cat[c], dtype=float) if by_cat[c] else np.array([], dtype=float)
            stats, mean = _five_number_and_mean(arr)
            boxes.append(stats); means.append(mean)

        points_by_temp: dict[str, list[list[float]]] = {}
        if not df.empty:
            for t, sub in df.groupby("Temp", dropna=False):
                pts = [
                    [cat_index.get(cc), float(v)]
                    for cc, v in zip(sub["type_category"], sub["ItemVal"])
                    if cc in cat_index
                ]
                points_by_temp[str(t)] = pts

        series.append({
            "station": f.station,
            "parameter_type": f.parameter_type,
            "box": boxes,
            "mean": means,
            "points_by_temp": points_by_temp,
        })

    params_readable = [f"{f.station}::{f.parameter_type}" for f in payload.factors]
    return {
        "x_field": payload.type_choice,
        "categories": categories,
        "params": params_readable,
        "series": series,
    }


# ====================== 多因子：明细表（严格对齐字段名） ======================

def generate_multi_table_data(payload: MultiFactorPayload) -> List[Dict[str, Any]]:
    engines = base.pick_engines_by_sites(payload.sites)

    where: list[str] = [
        '"PART_NO" ILIKE :part_no',
        '"EndTime" BETWEEN :start_date AND :end_date',
    ]
    params: dict = {
        "part_no": f"%{payload.part_no}%",
        "start_date": payload.start_date,
        "end_date": payload.end_date,
    }
    if payload.workorders:
        where.append('"WorkOrder" = ANY(:workorders)'); params["workorders"] = payload.workorders
    if payload.machines:
        where.append('"Host_Name" = ANY(:machines)'); params["machines"] = payload.machines
    if payload.channels:
        where.append('"CH"::int = ANY(:channels)'); params["channels"] = payload.channels
    if payload.wafer_types:
        where.append('"WAFER_TYPE" = ANY(:wafer_types)'); params["wafer_types"] = payload.wafer_types
    if payload.temps:
        where.append('"Temp"::text = ANY(:temps)'); params["temps"] = [str(t) for t in payload.temps]
    if payload.operators:
        where.append('"Operator" = ANY(:operators)'); params["operators"] = payload.operators

    stations = sorted({f.station for f in payload.factors if f.station})
    if stations:
        where.append('TRIM("Station") = ANY(:stations)')
        params["stations"] = [s.strip() for s in stations]

    param_types = sorted({f.parameter_type for f in payload.factors if f.parameter_type})
    if param_types:
        # 与 type1 风格一致：使用 TRIM + ANY
        # 这里用 “=” 精确匹配；如果你更倾向大小写不敏感，可改为 ILIKE ANY(:param_types)
        where.append('TRIM("ItemName") = ANY(:param_types)')
        params["param_types"] = [p.strip() for p in param_types]
    # ★ 关键修复：别名全部加双引号，避免 PG 折成小写
    sql = f"""
        SELECT
          "PART_NO"     AS "PART_NO",
          "SN"          AS "SN",
          "WorkOrder"   AS "WorkOrder",
          "Station"     AS "Station",
          "Operator"    AS "Operator",
          "Temp"        AS "Temp",
          "CH"          AS "CH",
          "WAFER"       AS "WAFER",
          "WAFER_TYPE"  AS "WAFER_TYPE",
          "ItemName"    AS "ItemName",
          CAST("ItemVal" AS double precision) AS "ItemVal",
          "EndTime"     AS "EndTime"
        FROM analyze_prep
        WHERE {' AND '.join(where)}
        ORDER BY "EndTime" DESC
        LIMIT 2000
    """
    df_list = [pd.read_sql(text(sql), con=eng, params=params) for eng in engines]
    if df_list:
        df = pd.concat(df_list, ignore_index=True)
    else:
        df = pd.DataFrame(columns=[
            "PART_NO","SN","WorkOrder","Station","Operator","Temp","CH",
            "WAFER","WAFER_TYPE","ItemName","ItemVal","EndTime"
        ])
    if df.empty:
        return []

    # 预置 WAFER_TYPE → 列
    wafer_cols = ["TIA","PIC","Laser","PD","PCBA","DSP"]
    for c in wafer_cols:
        if c not in df.columns:
            df[c] = None
    # 写入 WAFER 到相应类型列
    for idx, row in df.iterrows():
        wt = str(row.get("WAFER_TYPE") or "").strip()
        if wt in wafer_cols:
            df.at[idx, wt] = row.get("WAFER")

    # 选中参数（工站::参数）→ 列，值=ItemVal
    param_pairs = [(f.station, f.parameter_type) for f in payload.factors]
    param_cols = [f"{s}::{p}" for s, p in param_pairs]
    for c in param_cols:
        if c not in df.columns:
            df[c] = np.nan
    for idx, row in df.iterrows():
        pair = (row.get("Station"), row.get("ItemName"))
        if pair in param_pairs:
            col = f"{pair[0]}::{pair[1]}"
            df.at[idx, col] = row.get("ItemVal")

    # 聚合：同 key 合并
    key_cols = ["PART_NO","SN","WorkOrder","Station","Operator","Temp","CH","EndTime"]
    # 只挑我们要输出的列；顺序与前端一致
    out_cols = ["PART_NO","SN","WorkOrder","Station","Operator","Temp","CH"] \
               + wafer_cols + param_cols + ["ItemName","ItemVal","EndTime"]
    # 保障列存在（即使上游某些列被方言改名，也不会再抛异常）
    for col in out_cols:
        if col not in df.columns:
            df[col] = np.nan

    dfo = df[out_cols].sort_values("EndTime", ascending=False)
    agg_map = {**{c: 'max' for c in wafer_cols + param_cols}, 'ItemName': 'last', 'ItemVal': 'last', 'EndTime': 'last'}
    dfo = dfo.groupby(key_cols, as_index=False).agg(agg_map)

    # 序号
    dfo.insert(0, "row_no", range(1, len(dfo)+1))
    return dfo.to_dict(orient="records")
