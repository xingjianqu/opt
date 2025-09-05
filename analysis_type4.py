# app/services/analysis_type_4.py
#
# 两因子散点图：X 轴 = 参数 A 的 ItemVal，Y 轴 = 参数 B 的 ItemVal
# 不再按 WAFER / CH / EndTime 等做配对分组，只取两个参数各自的
# ItemVal 序列（按 EndTime 升序对齐，长度取最短的一侧）。
# ------------------------------------------------------------------------------

import urllib.parse
from sqlalchemy import text, create_engine
from sqlalchemy.orm import sessionmaker
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import io


# ---------- 数据库连接，与其它 analysis 保持一致 ----------
USER = 'wedata_it.szos_lei.ren'
PWD  = 'Wedata@2024'
HOST = '10.165.2.70'
PORT = 11345
DB   = 'dm_td'
uri = f"postgresql+psycopg2://{USER}:{urllib.parse.quote_plus(PWD)}@{HOST}:{PORT}/{DB}"
engine_pg = create_engine(uri)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine_pg)
session = SessionLocal()


def _remove_outliers(df: pd.Series) -> pd.Series:
    """IQR 方法剔除异常值（Series 版本）"""
    q1, q3 = df.quantile([0.25, 0.75])
    iqr = q3 - q1
    low, up = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return df[(df >= low) & (df <= up)]


# ------------------------------------------------------------------------------
def generate_scatterplot(

    engine,
    x_item: str,                 # X 轴 ItemName
    y_item: str,                 # Y 轴 ItemName
    start_date: str,
    end_date: str,
    part_no: str | None = None,
    filter_outliers: bool = False,
    db_session = None
) -> bytes:
    """
    直接分别拉取 x_item、y_item 的 ItemVal 列表，
    按时间排序后截取最短长度并做散点图。
    """
    # ---------- 1. SQL 查询函数 ----------
    def _query_item_vals(item_name: str) -> pd.Series:
        sql = """
            SELECT "ItemVal"
              FROM analyze_prep
             WHERE "ItemName" = :item
               AND "EndTime" BETWEEN :start AND :end
        """
        params = {"item": item_name, "start": start_date, "end": end_date}
        if part_no:
            sql += ' AND "PART_NO" LIKE :part'
            params["part"] = f"%{part_no}%"
        sql += ' ORDER BY "EndTime"'
        s = pd.read_sql(text(sql), con=engine, params=params)["ItemVal"]
        s = pd.to_numeric(s, errors="coerce").dropna()
        if filter_outliers:
            s = _remove_outliers(s)
        return s.reset_index(drop=True)  # 重新索引便于对齐

    # ---------- 2. 取两个参数的序列 ----------
    x_vals = _query_item_vals(x_item)
    y_vals = _query_item_vals(y_item)

    # ---------- 3. 截取到相同长度 ----------
    n = min(len(x_vals), len(y_vals))
    if n == 0:
        raise ValueError("查询结果为空，无法绘制散点图")
    x_vals = x_vals.iloc[:n]
    y_vals = y_vals.iloc[:n]

    # ---------- 4. 绘制散点 ----------
    plt.figure(figsize=(8, 5))
    sns.scatterplot(x=x_vals, y=y_vals, s=30, alpha=0.7)
    plt.title(f"{x_item} vs {y_item}")
    plt.xlabel(x_item)
    plt.ylabel(y_item)
    plt.grid(True, linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.show()

    # ---------- 5. 输出 PNG ----------
    buf = io.BytesIO()
    plt.savefig(buf, format="png")
    plt.close()
    buf.seek(0)
    return buf.getvalue()

generate_scatterplot(engine=engine_pg, x_item="RL(dB)",y_item="RSP_BefUV(W/A)", start_date='2025-01-01 00:00:00', end_date='2025-01-02 9:00:00')