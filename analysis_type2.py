# app/services/analysis_type_2.py

import urllib.parse
from sqlalchemy import text
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# ———— 与 analysis_type_1 相同的数据库连接配置 ————
PG_URI      = 'postgresql+psycopg2://wedata_it.szos_lei.ren:Wedata%402024@10.165.2.70:5432/dm_td'
user = 'wedata_it.szos_lei.ren'
password = 'Wedata@2024'
host = '10.165.2.70'
port = 11345
db   = 'dm_td'

pwd_quoted = urllib.parse.quote_plus(password)
uri = f"postgresql+psycopg2://{user}:{pwd_quoted}@{host}:{port}/{db}"
engine_pg = create_engine(uri)
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine_pg,
)
session = SessionLocal()

# 映射输入 “类型” 到数据库表中的实际字段名
TYPE_FIELD_MAP = {
    "工单":    '"WorkOrder"',
    "人员":    '"Operator"',
    "日期":    "End_time",
    "wafer":   '"WAFER"',
    "机台":    '"Station"',
    "7":       "type_field_7",
}

def _remove_outliers(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """基于 IQR 方法剔除异常值"""
    q1 = df[col].quantile(0.25)
    q3 = df[col].quantile(0.75)
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return df[(df[col] >= lower) & (df[col] <= upper)]

def generate_multifactor_boxplot(
    engine,
    type_choice: str,
    parameter_types: list[str],
    start_date: str,
    end_date: str,
    part_no: str = None,
    filter_outliers: bool = False,
    db_session = None
):
    """
    对多个因子（2–5 个 ItemName）画箱型图，并显示散点与均值折线。
    """
    # 1. 横坐标分组字段
    type_field = TYPE_FIELD_MAP.get(type_choice)
    if not type_field:
        raise ValueError(f"Invalid type_choice: {type_choice!r}")

    # 2. 构造 IN 子句
    #    安全起见，将参数列表拼成 SQL 字面量
    in_list = ",".join(f"'{pt}'" for pt in parameter_types)

    sql = f"""
        SELECT
            {type_field} AS type_category,
            "ItemName",
            "ItemVal"
          FROM analyze_prep
         WHERE "ItemName" IN ({in_list})
           AND "EndTime" BETWEEN :start_date AND :end_date
    """
    params = {"start_date": start_date, "end_date": end_date}

    if part_no:
        sql += " AND \"PART_NO\" LIKE :part_no"
        params["part_no"] = f"%{part_no}%"

    # 3. 读取数据
    df = pd.read_sql(text(sql), con=engine, params=params)
    df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce").dropna()

    # 4. 可选：剔除异常值（对所有因子统一处理）
    if filter_outliers:
        df = _remove_outliers(df, "ItemVal")

    # 5. 准备画图
    df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce")
    df = df.dropna(subset=["ItemVal"])
    if filter_outliers:
        df = _remove_outliers(df, "ItemVal")

    # 准备分组
        # 5. 获取所有类别
    categories = sorted(df["type_category"].dropna().unique())
    n_cat = len(categories)
    n_fac = len(parameter_types)

    # 6. 准备并排箱体的数据和位置
    width = 0.8 / n_fac
    data = []
    positions = []
    for i, cat in enumerate(categories):
        for j, item in enumerate(parameter_types):
            vals = df[
                (df["type_category"] == cat) &
                (df["ItemName"] == item)
                ]["ItemVal"].values
            data.append(vals)
            # 从 i-0.4 开始，每个箱体间隔 width
            positions.append(i - 0.4 + j * width + width / 2)

    # 7. 绘制箱型图
    plt.figure(figsize=(12, 6))
    bplots = plt.boxplot(
        data,
        positions=positions,
        widths=width,
        patch_artist=True,
        showmeans=True,
        meanprops=dict(marker='D', markeredgecolor='black', markerfacecolor='white'),
        medianprops=dict(color='black'),
        boxprops=dict(linewidth=1.2),
        flierprops=dict(marker='o', alpha=0.3),
    )
    # 可选：给不同因子上色
    colors = plt.rcParams['axes.prop_cycle'].by_key()['color']
    for patch, pos_idx in zip(bplots['boxes'], range(len(data))):
        patch.set_facecolor(colors[pos_idx % len(colors)])
        patch.set_alpha(0.6)

    # 8. 均值折线
    means = (
        df
        .groupby(["type_category", "ItemName"])["ItemVal"]
        .mean()
        .unstack()
        .reindex(index=categories, columns=parameter_types)
    )
    # for j, item in enumerate(parameter_types):
    #     xs = [i - 0.4 + j * width + width / 2 for i in range(n_cat)]
    #     plt.plot(
    #         xs,
    #         means[item].values,
    #         marker='o',
    #         linestyle='-',
    #         linewidth=2,
    #         label=f"{item} Mean"
    #     )

    # 9. 美化 & 输出
    plt.xticks(range(n_cat), categories)
    plt.xlabel(TYPE_FIELD_MAP[type_choice])
    plt.ylabel("ItemVal")
    plt.title(f"Multi-Factor Box Plot by {TYPE_FIELD_MAP[type_choice]}")
    plt.legend(bbox_to_anchor=(1.02, 1), loc='upper left')
    plt.tight_layout()

    # 8. 展示
    plt.show()

from sqlalchemy import text
from typing import List, Any, Dict

def _quote_ident(name: str) -> str:
    """安全地双引号包裹标识符（允许别名含特殊字符，如 (dB)）。"""
    return '"' + name.replace('"', '""') + '"'

def generate_pivot_table(
    conn,
    start_time: str,
    end_time: str,
    ItemName: List[str],          # 需要行转列的多个参数类型（2~N）
    part_no: str | None = None,
) -> list[Dict[str, Any]]:
    """
    从 analyze_prep 把多 ItemName 行转列：
      - 每个 ItemName 生成一列，值为 MAX(ItemVal)
      - 返回包含 序号 + 基础字段 + 各参数列 的记录列表（mappings）
    """

    if not ItemName:
        raise ValueError("ItemName 不能为空（需提供至少一个参数类型）")

    # 基础字段（保持顺序）
    base_cols = [
        '"PART_NO"', '"SN"', '"WorkOrder"', '"Station"', '"Operator"',
        '"WAFER"', '"Temp"', '"CH"', '"End_Time"'
    ]

    # 组装动态的 CASE...MAX 列
    case_cols = []
    params = {"start_time": start_time, "end_time": end_time}
    in_params = []
    for i, it in enumerate(ItemName):
        key = f"item_{i}"
        params[key] = it
        alias = _quote_ident(it)  # 列别名使用原始 ItemName（双引号保护）
        case_cols.append(
            f'MAX(CASE WHEN "ItemName" = :{key} THEN "ItemVal" END) AS {alias}'
        )
        in_params.append(f":{key}")

    # WHERE 条件
    where_sql = 'WHERE "End_Time" BETWEEN :start_time AND :end_time'
    if part_no:
        where_sql += ' AND "PART_NO" LIKE :part_no'
        params["part_no"] = f"%{part_no}%"

    # 仅拉取所需 ItemName（提高性能）
    where_sql += f' AND "ItemName" IN ({",".join(in_params)})'

    # 内层：按基础键分组 & 行转列
    inner_sql = f"""
        SELECT
            {", ".join(base_cols)},
            {", ".join(case_cols)}
        FROM analyze_prep
        {where_sql}
        GROUP BY {", ".join(base_cols)}
    """

    # 外层：加序号并排序（End_Time、SN、CH）
    select_cols = [f"t.{c}" for c in base_cols] + [f"t.{_quote_ident(it)}" for it in ItemName]
    outer_sql = f"""
        SELECT
            ROW_NUMBER() OVER (ORDER BY t."End_Time", t."SN", t."CH") AS "序号",
            {", ".join(select_cols)}
        FROM ({inner_sql}) AS t
        ORDER BY t."End_Time", t."SN", t."CH"
    """

    # 执行并返回字典列表（前端可直接渲染为表格）
    rows= conn.execute(text(outer_sql), params).mappings().all()

    return rows
generate_multifactor_boxplot(engine=engine_pg, type_choice='人员', parameter_types=["HEATA","TXCal","Icc(A)"], start_date='2025-01-01 00:00:00', end_date='2025-01-02 9:00:00')