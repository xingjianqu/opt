# app/services/analysis_type_3.py
# ------------------------------------------------------------------------------

import urllib.parse
from sqlalchemy import text
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import io

# ---------- 数据库连接（保持不变） ----------
user = 'wedata_it.szos_lei.ren'
password = 'Wedata@2024'
host = '10.165.2.70'
port = 11345
db   = 'dm_td'
pwd_quoted = urllib.parse.quote_plus(password)
uri = f"postgresql+psycopg2://{user}:{pwd_quoted}@{host}:{port}/{db}"
engine_pg = create_engine(uri)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine_pg)
session = SessionLocal()

def _remove_outliers(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """基于 IQR 的异常值剔除，与前两个 analysis 保持一致"""
    q1, q3 = df[col].quantile([0.25, 0.75])
    iqr = q3 - q1
    low, up = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return df[(df[col] >= low) & (df[col] <= up)]

# ------------------------------------------------------------------------------
def generate_multifactor_histogram(
    engine,
    parameter_types: list[str],     # 2–5 个 ItemName
    start_date: str,
    end_date: str,
    part_no: str = None,
    filter_outliers: bool = False,
    db_session = None
) -> bytes:
    """
    查询多因子数据并画重叠直方图（附带 KDE / 正态拟合线）。
    返回 PNG 图像二进制。
    """

    # ---------- 1. SQL 查询 ----------
    in_clause = ",".join(f"'{p}'" for p in parameter_types)
    sql = f"""
        SELECT "ItemName", "ItemVal"
          FROM analyze_prep
         WHERE "ItemName" IN ({in_clause})
           AND "EndTime" BETWEEN :start AND :end
           AND "ItemVal" not in ('0.01','0','NULL') or "ItemVal" is not NULL
    """
    params = {"start": start_date, "end": end_date}
    if part_no:
        sql += ' AND "PART_NO" LIKE :part_no'
        params["part_no"] = f"%{part_no}%"

    df = pd.read_sql(text(sql), con=engine, params=params)
    df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce").dropna()

    # ---------- 2. 异常值过滤 ----------
    if filter_outliers:
        df = _remove_outliers(df, "ItemVal")

    # ---------- 3. 绘制直方图 ----------
    plt.figure(figsize=(10, 6))
    colors = sns.color_palette("tab10", n_colors=len(parameter_types))

    for idx, item in enumerate(parameter_types):
        vals = df.loc[df["ItemName"] == item, "ItemVal"]
        sns.histplot(
            vals,
            bins=30,
            kde=True,              # KDE 曲线
            stat="frequency",
            color=colors[idx],
            label=item,
            alpha=0.5,
            edgecolor='black'
        )

    plt.title(f"Histogram of {', '.join(parameter_types)}")
    plt.xlabel("ItemVal")
    plt.ylabel("Frequency")
    plt.legend(title="Variable")
    plt.tight_layout()
    plt.show()
    # ---------- 4. 输出 PNG ----------
    buf = io.BytesIO()
    plt.savefig(buf, format="png")
    plt.close()
    buf.seek(0)
    return buf.getvalue()

generate_multifactor_histogram(engine=engine_pg, parameter_types=["TX_power_final(dBm)","Delta_Power","HEATA"], start_date='2025-01-01 00:00:00', end_date='2025-01-02 12:13:04')