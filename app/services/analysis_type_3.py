# app/services/analysis_type_3.py
from typing import List, Dict, Tuple
import pandas as pd
import numpy as np
from sqlalchemy import text

# 复用已有的连接/多库选择逻辑
from app.services.analysis_type_1 import (
    SessionLocal, engine_suzhou, pick_engines_by_sites
)

# ---------------------- 工具函数 ----------------------
def _cpk(mean: float, std: float, lsl: float | None, usl: float | None) -> float | None:
    """临时 CPK：min( (USL-mean)/(3σ), (mean-LSL)/(3σ) )，边界/σ无效则返回 None"""
    if std is None or std <= 0:
        return None
    vals = []
    if usl is not None:
        vals.append((usl - mean) / (3.0 * std))
    if lsl is not None:
        vals.append((mean - lsl) / (3.0 * std))
    if not vals:
        return None
    return float(min(vals))

def _freedman_diaconis_bins(values: np.ndarray, max_bins: int = 60) -> int:
    """Freedman–Diaconis rule 确定合理的分箱数量；限制到 [10, max_bins]"""
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    n = v.size
    if n < 2:
        return 1
    q75, q25 = np.percentile(v, [75, 25])
    iqr = q75 - q25
    if iqr <= 0:
        return min(max_bins, max(1, int(np.sqrt(n))))
    bin_width = 2 * iqr * (n ** (-1/3))
    if bin_width <= 0:
        return min(max_bins, max(1, int(np.sqrt(n))))
    bins = int(np.ceil((v.max() - v.min()) / bin_width))
    return max(10, min(max_bins, bins if bins > 0 else 1))

def _build_bins(global_values: np.ndarray) -> Tuple[np.ndarray, List[str]]:
    """给所有因子公用一组等宽分箱。返回 (bin_edges, bin_labels)"""
    if global_values.size == 0 or np.nanmin(global_values) == np.nanmax(global_values):
        a = float(np.nanmin(global_values) if global_values.size else 0.0)
        edges = np.array([a, a + 1e-9], dtype=float)
        labels = [f"[{a:.3f}, {a+1e-9:.3f})"]
        return edges, labels

    nb = _freedman_diaconis_bins(global_values)
    vmin = float(np.nanmin(global_values))
    vmax = float(np.nanmax(global_values))
    edges = np.linspace(vmin, vmax, nb + 1)
    labels = [f"[{edges[i]:.3f}, {edges[i+1]:.3f})" for i in range(nb)]
    return edges, labels

# ---------------------- 直方图数据 ----------------------
def generate_histogram_data_multi(
    engines: List,
    factors: List[Dict[str, str]],  # [{'station','parameter_type'}, ...]
    start_date: str,
    end_date: str,
    *,
    part_no: str,
    filter_outliers: bool = False,
):
    """
    返回：
    {
      "bin_labels": [...],
      "series": [
        {"name": "...", "counts": [...], "mean":..., "std":..., "cpk":..., "n":...},
        ...
      ]
    }
    """
    # 收集每个因子的值，以及用于 CPK 的 SpecMin/SpecMax
    factor_values: List[np.ndarray] = []
    factor_specs:  List[Tuple[float | None, float | None]] = []
    factor_names:  List[str] = []

    for fx in factors:
        station = fx["station"]
        item    = fx["parameter_type"]

        where = [
            '"EndTime" BETWEEN :start AND :end',
            '"PART_NO" ILIKE :part_no',
            '"Station" ILIKE :station',
            'TRIM("ItemName") ILIKE TRIM(:item)'
        ]
        sql = f"""
            SELECT "ItemVal","SpecMin","SpecMax"
            FROM analyze_prep
            WHERE {' AND '.join(where)}
        """
        params = {
            "start": start_date,
            "end": end_date,
            "part_no": f"%{part_no}%",
            "station": station,
            "item": item,
        }

        # 多库合并
        frames = [pd.read_sql(text(sql), con=eng, params=params) for eng in engines]
        df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["ItemVal","SpecMin","SpecMax"])

        # 清洗
        for col in ["ItemVal","SpecMin","SpecMax"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        if filter_outliers and {"SpecMin","SpecMax"}.issubset(df.columns):
            has_bounds = df[["SpecMin","SpecMax"]].notna().all(axis=1)
            if has_bounds.any():
                df = df.loc[~has_bounds | ((df["ItemVal"] >= df["SpecMin"]) & (df["ItemVal"] <= df["SpecMax"]))]

        vals = df["ItemVal"].dropna().astype(float).values if "ItemVal" in df else np.array([], dtype=float)
        factor_values.append(vals)

        # 用中位数代表该因子规格上下限（若无则 None）
        lsl = float(df["SpecMin"].dropna().median()) if "SpecMin" in df and df["SpecMin"].notna().any() else None
        usl = float(df["SpecMax"].dropna().median()) if "SpecMax" in df and df["SpecMax"].notna().any() else None
        factor_specs.append((lsl, usl))

        factor_names.append(f"{item} @ {station}")

    # 全局分箱（所有因子的值合并）
    global_values = np.concatenate([v for v in factor_values if v.size > 0]) if factor_values else np.array([])
    if global_values.size == 0:
        return {"bin_labels": [], "series": []}

    bin_edges, bin_labels = _build_bins(global_values)

    # 每个因子做直方计数 + 统计
    out_series = []
    for name, vals, (lsl, usl) in zip(factor_names, factor_values, factor_specs):
        if vals.size == 0:
            out_series.append({"name": name, "counts": [0]* (len(bin_edges)-1), "mean": None, "std": None, "cpk": None, "n": 0})
            continue
        counts, _ = np.histogram(vals, bins=bin_edges)
        mean = float(np.mean(vals))
        std  = float(np.std(vals, ddof=1)) if vals.size > 1 else 0.0
        cpk  = _cpk(mean, std, lsl, usl)
        out_series.append({
            "name": name,
            "counts": counts.tolist(),
            "mean": mean,
            "std":  std,
            "cpk":  cpk,
            "n":    int(vals.size),
        })

    return {
        "bin_labels": bin_labels,
        "series": out_series,
    }

# ---------------------- 明细表（多因子合并 & Wafer 行转列） ----------------------
# 固定 6 列
FIXED_WAFER_TYPES = ["TIA", "PIC", "Laser", "PD", "PCBA", "DSP"]

def generate_histogram_table_multi(
    engines: List,
    factors: List[Dict[str, str]],
    start_date: str,
    end_date: str,
    *,
    part_no: str,
    limit: int = 2000,
):
    """
    合并所选因子的明细（允许多因子一起返回）
    - 行转列1：ItemName -> 各参数列，值为 ItemVal（聚合函数 MAX）
    - 行转列2：WAFER_TYPE -> TIA/PIC/... 六列（无值则为空）
    返回: {"rows": List[dict], "param_cols": List[str]}
    """
    # 1) 收集条件
    #   * 参数列顺序：按前端因子顺序去重
    items_order = []
    seen = set()
    for fx in factors:
        nm = fx["parameter_type"]
        if nm not in seen:
            items_order.append(nm)
            seen.add(nm)

    stations = sorted({ f["station"] for f in factors })
    items    = sorted({ f["parameter_type"] for f in factors })

    where = [
        '"EndTime" BETWEEN :start AND :end',
        '"PART_NO" ILIKE :part_no',
        '"Station" = ANY(:stations)',
        '"ItemName" = ANY(:items)'
    ]
    sql = f"""
        SELECT
            "PART_NO","SN","WorkOrder","Station","Operator",
            "Temp","CH","ItemName","ItemVal","EndTime",
            "WAFER_TYPE","WAFER"
        FROM analyze_prep
        WHERE {' AND '.join(where)}
    """
    params = {
        "start": start_date,
        "end": end_date,
        "part_no": f"%{part_no}%",
        "stations": stations,
        "items": items,
    }

    # 2) 取数并合并
    frames = [pd.read_sql(text(sql), con=eng, params=params) for eng in engines]
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["PART_NO","SN","WorkOrder","Station","Operator","Temp","CH","ItemName","ItemVal","EndTime","WAFER_TYPE","WAFER"]
    )
    if df.empty:
        return {"rows": [], "param_cols": items_order}

    # 3) 规范字段 & 关键键
    keys_base = ["PART_NO","SN","WorkOrder","Station","Operator","Temp","CH","EndTime"]
    for k in keys_base:
        if k not in df.columns:
            df[k] = pd.NA
    if "ItemName" not in df.columns:
        df["ItemName"] = pd.NA
    if "ItemVal" not in df.columns:
        df["ItemVal"] = pd.NA
    if "WAFER_TYPE" not in df.columns:
        df["WAFER_TYPE"] = pd.NA
    if "WAFER" not in df.columns:
        df["WAFER"] = pd.NA

    # 4) 行转列1：参数类型 -> 列，值为 ItemVal（MAX 聚合）
    df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce")
    param_pv = (
        pd.pivot_table(
            df,
            index=keys_base,
            columns="ItemName",
            values="ItemVal",
            aggfunc="max"      # ← 按你的要求使用 MAX
        )
        .reset_index()
        if not df["ItemName"].isna().all()
        else df[keys_base].drop_duplicates().copy()
    )

    # 让参数列顺序按前端因子顺序（items_order），并补齐不存在的列
    for col in items_order:
        if col not in param_pv.columns:
            param_pv[col] = pd.NA
    # 同时保留 pivot 过程中产生但不在 items_order 的参数（放在末尾）
    other_param_cols = [c for c in param_pv.columns if c not in keys_base and c not in items_order]
    param_pv = param_pv[keys_base + items_order + other_param_cols]

    # 5) 行转列2：WAFER_TYPE -> 六列（无值就空）
    do_pivot_wafer = (df['WAFER'].notna().any() and df['WAFER_TYPE'].notna().any())
    if do_pivot_wafer:
        wafer_pv = (
            pd.pivot_table(
                df,
                index=keys_base,
                columns="WAFER_TYPE",
                values="WAFER",
                aggfunc="first"
            )
            .reset_index()
        )
    else:
        wafer_pv = df[keys_base].drop_duplicates().copy()

    for t in FIXED_WAFER_TYPES:
        if t not in wafer_pv.columns:
            wafer_pv[t] = pd.NA
    wafer_pv = wafer_pv[keys_base + FIXED_WAFER_TYPES]

    # 6) 合并：参数列 + wafer 列
    table = param_pv.merge(wafer_pv, on=keys_base, how="outer")

    # 7) 排序、row_no、限制条数
    table = table.sort_values(by=["EndTime","SN","CH"], ascending=[False, True, True]).reset_index(drop=True)
    table.insert(0, "row_no", range(1, len(table) + 1))
    table = table.head(limit)

    # 可选：时间转字符串，避免前端解析问题
    if "EndTime" in table.columns:
        try:
            table["EndTime"] = pd.to_datetime(table["EndTime"]).dt.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            table["EndTime"] = table["EndTime"].astype(str)

    table = table.replace([np.inf, -np.inf], np.nan)
    table = table.astype(object).where(pd.notna(table), None)

    return {"rows": table.to_dict(orient="records"), "param_cols": items_order}
