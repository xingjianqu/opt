import urllib.parse
from sqlalchemy import text
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import pprint

PG_URI      = 'postgresql+psycopg2://wedata_it.szos_lei.ren:Wedata%402024@10.165.2.70:5432/dm_td'
user = 'wedata_it.szos_lei.ren'
password = 'Wedata@2024'
host = '10.165.2.70'
port = 11345
db   = 'dm_td'

pwd_quoted = urllib.parse.quote_plus(password)  # 会把 '@' 转成 '%40'
uri = f"postgresql+psycopg2://{user}:{pwd_quoted}@{host}:{port}/{db}"
engine_pg = create_engine(uri)
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine_pg,
)
session = SessionLocal()


# app/services/analysis_type_6.py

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

    pprint.pprint(rows)
    return rows


result = generate_pivot_table(conn=session, ItemName=["RL(dB)","RSP_BefUV(W/A)","Delta Power(dB)"], start_time='2025-01-01 00:00:00', end_time='2025-01-02 9:00:00')


# def gererate_table(
#     conn,
#     start_time,
#     end_time,
#     ItemName,
#     part_no = None,
#
# ):
#     sql = text(f"""
#             SELECT
#                 "PART_NO",
#                 "SN",
#                 "WorkOrder",
#                 "Station",
#                 "Operator",
#                 "WAFER",
#                 "Temp",
#                 "CH",
#                 "ItemName",
#                 "ItemVal",
#                 "End_Time"
#                 ""
#              FROM (SELECT * FROM analyze_prep WHERE "End_Time" BETWEEN :start_time AND :end_time) AS SRC
#              PIVOT(MAX(ItemVal) FOR ItemName in ([:para_1],[:para_2]))as p
#              WHERE "PART_NO" LIKE '260%'
#              AND "ItemName" = :item_name
#              AND"End_Time" BETWEEN :start_time AND :end_time
#              ORDER BY "End_Time" DESC
#
#         """)
#
#     #             And "Station" = {Station}
#     params = {
#         "item_name": ItemName,
#         "start_time": start_time,
#         "end_time": end_time,
#     }
#     print(sql, params)
#     result = conn.execute(sql, params).mappings().all()
#     print(result)
#     session.close()