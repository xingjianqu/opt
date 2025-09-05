import urllib.parse
from sqlalchemy import text, create_engine
from sqlalchemy.orm import sessionmaker
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import io


# ---------- 数据库连接（保持统一） ----------
USER = 'wedata_it.szos_lei.ren'
PWD  = 'Wedata@2024'
HOST = '10.165.2.70'
PORT = 11345
DB   = 'dm_td'
uri = f"postgresql+psycopg2://{USER}:{urllib.parse.quote_plus(PWD)}@{HOST}:{PORT}/{DB}"
engine_pg = create_engine(uri)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine_pg)
session = SessionLocal()


def _remove_outliers(s: pd.Series) -> pd.Series:
    """IQR 异常值剔除（Series 版）"""
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    low, up = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return s[(s >= low) & (s <= up)]


# ------------------------------------------------------------------------------
def generate_lineplot(
    engine,
    parameter_types: list[str],    # 2–5 个 ItemName
    start_date: str,
    end_date: str,
    part_no: str | None = None,
    filter_outliers: bool = False,
    db_session = None
) -> bytes:
    """
    查询多因子 ItemVal，按 SN-CH（通道）组合排序，绘制折线图。
    """

    # ---------- 1. SQL 查询 ----------
    in_clause = ",".join(f"'{p}'" for p in parameter_types)
    sql = f"""
        SELECT "SN", "CH", "ItemName", "ItemVal"
          FROM analyze_prep
         WHERE "ItemName" IN ({in_clause})
         AND ("ItemVal" NOT IN ('0') AND "ItemVal" IS NOT NULL)
         AND "EndTime" BETWEEN :start AND :end
    """
    params = {"start": start_date, "end": end_date}
    if part_no:
        sql += ' AND "PART_NO" LIKE :part'
        params["part"] = f"%{part_no}%"

    df = pd.read_sql(text(sql), con=engine, params=params)
    df["ItemVal"] = pd.to_numeric(df["ItemVal"], errors="coerce").dropna()

    # ---------- 2. 构造 X 轴键  〈SN〉-〈CH〉 ----------
    df["sn_ch"] = df["SN"].astype(str) + "-" + df["CH"].astype(str)

    # ---------- 3. 可选：剔除异常值 ----------
    if filter_outliers:
        df["ItemVal"] = _remove_outliers(df["ItemVal"])

    # ---------- 4. Pivot 成宽表（用 MultiIndex: SN, CH） ----------
    pivot = (
        df.pivot_table(
            index=["SN", "CH"],  # ← 关键：两级索引
            columns="ItemName",
            values="ItemVal",
            aggfunc="mean"
        )
        .reindex(columns=parameter_types)  # 保持列顺序
        .sort_index(level=["SN", "CH"])  # 按 SN->CH 排序
    )

    fig, ax = plt.subplots(figsize=(12, 6))

    # 1) 画多因子折线（不要点）
    colors = sns.color_palette("tab10", n_colors=len(parameter_types))
    xs = range(len(pivot.index))  # 0 … N-1
    for idx, item in enumerate(parameter_types):
        ax.plot(xs, pivot[item], lw=2, label=item, color=colors[idx])

    # ---------------- 两层 X 轴标签 ----------------
    # minor：CH（紧贴坐标轴，数字 1/2/3/4 ...）
    minor_locs = list(xs)
    minor_labels = [str(ch) for ch in pivot.index.get_level_values(1)]
    ax.set_xticks(minor_locs, minor=True)
    ax.set_xticklabels(minor_labels, minor=True, fontsize=9)
    ax.tick_params(axis='x', which='minor', pad=2)

    # major：SN（每组 CH 的中点处显示 SN）
    major_locs, major_labels = [], []
    pos = 0
    for sn, grp in pivot.groupby(level=0):
        size = len(grp)
        major_locs.append(pos + (size - 1) / 2)  # 组中心
        major_labels.append(str(sn))
        pos += size

    ax.set_xticks(major_locs)  # 默认 major
    ax.set_xticklabels(major_labels, rotation=0, ha='center', fontsize=9)
    ax.tick_params(axis='x', which='major', pad=16)  # 让 SN 在下行，留出层次感




    # 4) 可选：在 SN 之间画竖线分隔
    # for pos in major_locs:
    #     ax.axvline(pos + (len(grp) / 2), color='grey', alpha=0.3, linestyle='--')

    # ------------------------------------------------------------------
    ax.set_xlabel("SN  /  CH")
    ax.set_ylabel("ItemVal")
    ax.set_title("Multi-Factor Trend by SN & CH")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend()

    fig.tight_layout()
    plt.show()

    # —— 以下保存 PNG 并返回二进制保持不变 ——
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()

generate_lineplot(engine=engine_pg, part_no='260',parameter_types=["Icc(A)","TX_power_final(dBm)","RXCal"], start_date='2025-01-02 8:30:00', end_date='2025-01-02 9:00:00')