# app/services/analysis_type_2.py
from typing import List, Dict, Optional
import pandas as pd
from sqlalchemy import text
from app.services.analysis_type_1 import (
    TYPE_FIELD_MAP, pick_engines_by_sites,  # 直接用你已有的映射/引擎选择
)  # 仅导入所需；如需避免循环依赖，可复制 TYPE_FIELD_MAP

# —— 多因子箱线图数据 —— #
def generate_boxplot_data_multi(
    engines: List,                 # 由 sites 挑好的引擎列表（和 type1 一致）
    type_choice: str,
    factors: List[Dict[str, str]], # [{station, parameter_type}, ...] 2~5 个
    start_date: str,
    end_date: str,
    *,
    part_no: str,
    filter_outliers: bool = False,
    workorders: Optional[List[str]] = None,
    machines: Optional[List[str]] = None,
    channels: Optional[List[int]] = None,
    wafer_types: Optional[List[str]] = None,
    temps: Optional[List[str]] = None,
):
    import pandas as pd
    from sqlalchemy import text
    from collections import Counter
    import numpy as np

    # 1) 横坐标字段
    type_field = TYPE_FIELD_MAP.get(type_choice)
    if not type_field:
        raise ValueError(f"Invalid type_choice: {type_choice!r}")

    # 2) 通用 WHERE 片段
    common_where = [
        '"EndTime" BETWEEN :start AND :end',
        '"PART_NO" ILIKE :part_no',
    ]
    params_base = {
        "start": start_date,
        "end": end_date,
        "part_no": f"%{part_no}%",
    }
    if workorders:
        common_where.append('"WorkOrder" = ANY(:workorders)')
        params_base["workorders"] = workorders
    if machines:
        common_where.append('"Host_Name" = ANY(:machines)')
        params_base["machines"] = machines
    if channels:
        common_where.append('"CH"::int = ANY(:channels)')
        params_base["channels"] = channels
    if wafer_types:
        common_where.append('"WAFER_TYPE" = ANY(:wafer_types)')
        params_base["wafer_types"] = wafer_types
    if temps:
        # 统一转字符串比较，避免小数精度影响
        common_where.append('"Temp"::text = ANY(:temps)')
        params_base["temps"] = [str(t) for t in temps]

    # 3) 针对每个因子分别查询（ItemName + Station）
    per_factor_frames: List[pd.DataFrame] = []
    factor_names: List[str] = []
    for fx in factors:
        station = fx["station"]
        item    = fx["parameter_type"]
        where = [
            f'{type_field} IS NOT NULL',
            '"Station" ILIKE :station',
            'TRIM("ItemName") ILIKE TRIM(:item)',
            *common_where
        ]
        sql = f"""
            SELECT {type_field} AS type_category,
                   "ItemVal","SpecMin","SpecMax"
            FROM analyze_prep
            WHERE {' AND '.join(where)}
        """
        params = dict(params_base)
        params.update({"station": station, "item": item})
        df_list = [pd.read_sql(text(sql), con=eng, params=params) for eng in engines]
        df = pd.concat(df_list, ignore_index=True) if df_list else pd.DataFrame(
            columns=["type_category","ItemVal","SpecMin","SpecMax"]
        )

        # 清洗
        for c in ["ItemVal","SpecMin","SpecMax"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.dropna(subset=["ItemVal"])
        df["type_category"] = df["type_category"].astype(str)
        df["__factor__"] = item     # 标记该行属于哪个参数因子

        per_factor_frames.append(df)
        factor_names.append(item)

    if not per_factor_frames:
        return {
            "x_field": type_choice,
            "categories": [],
            "series": [],
            "outliers_by_factor": [],
            "spec_min": None, "spec_max": None,
            "global_mean": None, "global_std": None, "global_cpk": None,
            "sample_count": 0,
            "pivot_params": factor_names
        }

    # 合并后取全集类别
    all_df = pd.concat(per_factor_frames, ignore_index=True) if len(per_factor_frames) > 1 else per_factor_frames[0]
    categories = sorted(all_df["type_category"].dropna().unique())

    # 5数与离群点
    def five_nums(series: pd.Series):
        if series.empty: return None
        s = series.astype(float)
        return [float(s.min()), float(s.quantile(0.25)), float(s.median()),
                float(s.quantile(0.75)), float(s.max())]

    def outlier_points(series: pd.Series, x_idx: int):
        """返回该分组的离群点二维坐标：[ [xIndex, value], ... ]（IQR 1.5倍规则）"""
        if series.empty: return []
        s = series.astype(float)
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        low, high = q1 - 1.5*iqr, q3 + 1.5*iqr
        vals = s[(s < low) | (s > high)]
        return [[x_idx, float(v)] for v in vals.tolist()]

    # 组装多系列（每个参数因子一个 boxplot 系列）
    series_out = []
    outliers_by_factor = []  # [{name, points: [[idx,val], ...]}]
    for item in factor_names:
        sub = all_df[all_df["__factor__"] == item]
        row_data, out_points = [], []
        for idx, cat in enumerate(categories):
            vals = sub.loc[sub["type_category"] == cat, "ItemVal"]
            row_data.append(five_nums(vals))
            out_points += outlier_points(vals, idx)
        series_out.append({"name": item, "data": row_data})
        outliers_by_factor.append({"name": item, "points": out_points})

    # —— 全局规格上下限（取众数/最常见的上下限；若不可得则 None）——
    spec_pairs = all_df.dropna(subset=["SpecMin","SpecMax"])[["SpecMin","SpecMax"]]
    if not spec_pairs.empty:
        # 使用（SpecMin, SpecMax）成对的众数
        pair_tuples = list(map(tuple, spec_pairs.round(9).to_numpy()))
        ((spec_min, spec_max), _) = Counter(pair_tuples).most_common(1)[0]
        spec_min = float(spec_min); spec_max = float(spec_max)
    else:
        spec_min = None; spec_max = None

    # —— 全局均值/标准差/CPK ——（跨所有因子与类别的样本）
    all_vals = all_df["ItemVal"].astype(float).to_numpy()
    global_mean = float(np.mean(all_vals)) if all_vals.size else None
    global_std  = float(np.std(all_vals, ddof=1)) if all_vals.size > 1 else None
    # 临时 CPK 公式：min( (USL-mean)/(3σ), (mean-LSL)/(3σ) )
    if global_std and global_std > 0 and spec_min is not None and spec_max is not None:
        cpk1 = (spec_max - global_mean) / (3.0 * global_std)
        cpk2 = (global_mean - spec_min) / (3.0 * global_std)
        global_cpk = float(min(cpk1, cpk2))
    else:
        global_cpk = None

    return {
        "x_field": type_choice,
        "categories": categories,
        "series": series_out,             # 多 boxplot
        "outliers_by_factor": outliers_by_factor,  # 多 scatter
        "spec_min": spec_min, "spec_max": spec_max,
        "global_mean": global_mean, "global_std": global_std, "global_cpk": global_cpk,
        "sample_count": int(all_vals.size),
        "pivot_params": factor_names,     # 表格行转列会用到
    }


# —— 多因子行转列数据表 —— #
def generate_table_multi(
    engines: List,
    factors: List[Dict[str, str]],   # [{station, parameter_type}]
    start_date: str,
    end_date: str,
    *,
    part_no: str,
    workorders: Optional[List[str]] = None,
    machines: Optional[List[str]] = None,
    channels: Optional[List[int]] = None,
    wafer_types: Optional[List[str]] = None,
    temps: Optional[List[str]] = None,
):
    """
    返回两类透视后的明细：
    - 固定 6 列的 WAFER_TYPE → 列（值= WAFER）
    - 选择的参数类型 → 列（值 = ItemVal, 使用 MAX 聚合）
    最终字段顺序：
      row_no, PART_NO, SN, WorkOrder, Station, Operator,
      [TIA,PIC,Laser,PD,PCBA,DSP],
      [动态参数列...],
      Temp, CH, EndTime
    """
    # 固定 WaferType 列
    WAFER_TYPES = ['TIA', 'PIC', 'Laser', 'PD', 'PCBA', 'DSP']

    # 1) 共同 WHERE
    common_where = [
        '"EndTime" BETWEEN :start AND :end',
        '"PART_NO" ILIKE :part_no',
    ]
    params_base = {"start": start_date, "end": end_date, "part_no": f"%{part_no}%"}
    if workorders:
        common_where.append('"WorkOrder" = ANY(:workorders)')
        params_base["workorders"] = workorders
    if machines:
        common_where.append('"Host_Name" = ANY(:machines)')
        params_base["machines"] = machines
    if channels:
        common_where.append('"CH"::int = ANY(:channels)')
        params_base["channels"] = channels
    if wafer_types:
        common_where.append('"WAFER_TYPE" = ANY(:wafer_types)')
        params_base["wafer_types"] = wafer_types
    if temps:
        common_where.append('"Temp"::text = ANY(:temps)')
        params_base["temps"] = [str(t) for t in temps]

    # 2) 仅收集“选中的 (ItemName, Station)”数据
    ors = []
    params = dict(params_base)
    for i, fx in enumerate(factors, 1):
        ors.append(f'(TRIM("ItemName") ILIKE TRIM(:p{i}) AND "Station" ILIKE :s{i})')
        params[f"p{i}"] = fx["parameter_type"]
        params[f"s{i}"] = fx["station"]

    base_sql = f"""
        SELECT
            "PART_NO","SN","WorkOrder","Station","Operator",
            "Temp","CH","ItemName","ItemVal","EndTime",
            "WAFER_TYPE","WAFER"
        FROM analyze_prep
        WHERE ( {' OR '.join(ors)} )
          AND {' AND '.join(common_where)}
    """

    # 3) 透视 A：参数类型 → 列（值=ItemVal；MAX 聚合）
    param_cols = [fx["parameter_type"] for fx in factors]
    pivot_params_expr = ",\n                ".join(
        [f'MAX(CASE WHEN TRIM("ItemName") ILIKE TRIM(\'{c}\') THEN "ItemVal" END) AS "{c}"' for c in param_cols]
    )

    # 4) 透视 B：WaferType → 列（值=WAFER；MAX 聚合；固定 6 列）
    pivot_wafers_expr = ",\n                ".join(
        [f'MAX(CASE WHEN "WAFER_TYPE" = \'{t}\' THEN "WAFER" END) AS "{t}"' for t in WAFER_TYPES]
    )

    sql = f"""
        WITH base AS (
            {base_sql}
        ),
        pivoted AS (
            SELECT
                b."PART_NO", b."SN", b."WorkOrder", b."Station", b."Operator",
                {pivot_wafers_expr},
                {pivot_params_expr},
                b."Temp", b."CH", b."EndTime"
            FROM base b
            GROUP BY
                b."PART_NO", b."SN", b."WorkOrder", b."Station", b."Operator",
                b."Temp", b."CH", b."EndTime"
        )
        SELECT
            ROW_NUMBER() OVER (ORDER BY "EndTime" DESC, "SN", "CH") AS "row_no",
            "PART_NO","SN","WorkOrder","Station","Operator",
            {", ".join([f'"{t}"' for t in WAFER_TYPES])},
            {", ".join([f'"{c}"' for c in param_cols])},
            "Temp","CH","EndTime"
        FROM pivoted
        ORDER BY "EndTime" DESC
        LIMIT 2000
    """

    frames = []
    for eng in engines:
        frames.append(pd.read_sql(text(sql), con=eng, params=params))
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    # 输出：数据 + 动态参数列（供前端生成列头）
    return df.to_dict(orient="records"), param_cols
