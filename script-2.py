import os
import pandas as pd
import urllib.parse
import oracledb
from sqlalchemy import create_engine
import pyodbc
import time
from datetime import timedelta

# --- 配置参数 ---
MSSQL_CONN_STR = (
    'DRIVER={ODBC Driver 17 for SQL Server};'
    'SERVER=10.160.0.85,1433;'
    'DATABASE=iCoRDAppDB;'
    'UID=ATSUser;PWD=ats#inno2014;'
    'Connection Timeout=5;'
)
ORACLE_DSN = '10.160.1.49:1521/ORCL'
ORACLE_USER = 'OpticalMES'
ORACLE_PWD  = 'OPMES202312'
PG_URI      = 'postgresql+psycopg2://wedata_it.szos_lei.ren:Wedata%402024@10.165.2.70:5432/dm_td'

BATCH_SIZE = 10000
WINDOW_MINUTES = 10
WATERMARK_FILE = 'watermark.txt'

# --- 读取或初始化高水位（时间+ID） ---
if os.path.exists(WATERMARK_FILE):
    with open(WATERMARK_FILE) as f:
        last_time_str, last_id_str = f.read().strip().split(',')
    last_time = pd.to_datetime(last_time_str)
    last_id = int(last_id_str)
else:
    last_time = pd.Timestamp('2025-01-01 00:00:00')
    last_id = 0

# --- 建立数据库连接 ---
mssql_conn = pyodbc.connect(MSSQL_CONN_STR)
oracle_conn_su = oracledb.connect(user=ORACLE_USER, password=ORACLE_PWD, dsn=ORACLE_DSN)
oracle_conn_tong = oracledb.connect(user='OpticalMES', password='OPMES202312', dsn='10.170.0.47:1521/ORCL')
oracle_conn_tai = oracledb.connect(user='OpticalMES', password='OPMES202312', dsn='10.190.0.171:1521/ORCL')

user = 'wedata_it.szos_lei.ren'
password = 'Wedata@2024'
host = '10.165.2.70'
port = 11345
db   = 'dm_td'

pwd_quoted = urllib.parse.quote_plus(password)  # 会把 '@' 转成 '%40'
uri = f"postgresql+psycopg2://{user}:{pwd_quoted}@{host}:{port}/{db}"
engine_pg = create_engine(uri)

cursor = mssql_conn.cursor()

# --- 主循环：按高水位分批读取、合并、写入 ---
columns = None
flag = True
while True:
    window_start = pd.to_datetime(last_time)
    window_end   = window_start + timedelta(minutes=WINDOW_MINUTES)

    sql = """
    SELECT *
    FROM [iCoRDAppDB].[dbo].[GlbAppTestRec] A WITH (NOLOCK)
    INNER JOIN [iCoRDAppDB].[dbo].[GlbAppTestData] B WITH (NOLOCK)
      ON A.ID = B.TestID
    WHERE A.End_Time >= ? AND A.End_Time < ?
    ORDER BY A.End_Time ASC
    """
    cursor.execute(sql, (window_start, window_end))

    had_any = False
    if columns is None:
        columns = [c[0] for c in cursor.description]

    while True:
        rows = cursor.fetchmany(BATCH_SIZE)  # 用 BATCH_SIZE 作为流式拉取粒度
        if not rows:
            break

        had_any = True

        # === 以下保持你原有的处理逻辑不变 ===
        df_ms = pd.DataFrame.from_records(rows, columns=columns)
        df_ms = df_ms.loc[:, ~df_ms.columns.duplicated()]
        df_ms['SN'] = df_ms['SN'].astype(str)

        # 动态查询 Oracle 映射（你的原逻辑保持不变）
        sn_list = (df_ms['SN']
                   .dropna()
                   .astype(str)
                   .str.strip()
                   .replace('', pd.NA)
                   .dropna()
                   .unique()
                   .tolist())
        print(sn_list)
        def chunked(seq, size=1000):
            for i in range(0, len(seq), size):
                yield seq[i:i + size]

        df_wafer_parts, df_pn_parts = [], []
        for ch in chunked(sn_list, 1000):
            in_clause = ",".join("'" + s.replace("'", "''") + "'" for s in ch)
            df_wafer_parts.append(pd.read_sql(
                "SELECT rmc.subsn as SN, CASE WHEN c.material_category IS NOT NULL THEN c.material_category ELSE material_property END AS WAFER_TYPE, ms.supplier_lot as WAFER "
                "FROM r_lot_matx rmc "
                "LEFT JOIN C_MAT_MATX c ON rmc.material = c.material  "
                "LEFT JOIN R_MWC_MQSM ms ON rmc.lot_number = ms.lot_number and ms.is_active = 'Y'"
                "where (c.material_category IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' ) OR c.material_property IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' )) "
                f"AND rmc.subsn IN ({in_clause}) AND rmc.is_active='Y' AND rmc.status = 'OK'"
                "UNION ALL "
                "SELECT A.subsn as SN, CASE WHEN c.material_category IS NOT NULL THEN c.material_category ELSE material_property END AS WAFER_TYPE, ms.supplier_lot as WAFER "
                "FROM R_LOT_LOTX A "
                "LEFT JOIN r_lot_matx rmc ON A.SN=rmc.SN AND rmc.SUBSN='N/A'"
                "LEFT JOIN C_MAT_MATX c ON rmc.material = c.material "
                "LEFT JOIN R_MWC_MQSM ms ON rmc.lot_number = ms.lot_number and ms.is_active = 'Y'"
                "where (c.material_category IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' ) OR c.material_property IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' )) "
                f"AND A.SUBSN IN ({in_clause})  AND rmc.is_active='Y' AND rmc.status = 'OK'"
                , con=oracle_conn_su))

            df_wafer_parts.append(pd.read_sql(
                "SELECT rmc.subsn as SN, CASE WHEN c.material_category IS NOT NULL THEN c.material_category ELSE material_property END AS WAFER_TYPE, ms.supplier_lot as WAFER "
                "FROM r_lot_matx rmc "
                "LEFT JOIN C_MAT_MATX c ON rmc.material = c.material  "
                "LEFT JOIN R_MWC_MQSM ms ON rmc.lot_number = ms.lot_number and ms.is_active = 'Y'"
                "where (c.material_category IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' ) OR c.material_property IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' )) "
                f"AND rmc.subsn IN ({in_clause}) AND rmc.is_active='Y' AND rmc.status = 'OK'"
                "UNION ALL "
                "SELECT A.subsn as SN, CASE WHEN c.material_category IS NOT NULL THEN c.material_category ELSE material_property END AS WAFER_TYPE, ms.supplier_lot as WAFER "
                "FROM R_LOT_LOTX A "
                "LEFT JOIN r_lot_matx rmc ON A.SN=rmc.SN AND rmc.SUBSN='N/A'"
                "LEFT JOIN C_MAT_MATX c ON rmc.material = c.material "
                "LEFT JOIN R_MWC_MQSM ms ON rmc.lot_number = ms.lot_number and ms.is_active = 'Y'"
                "where (c.material_category IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' ) OR c.material_property IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' )) "
                f"AND A.SUBSN IN ({in_clause})  AND rmc.is_active='Y' AND rmc.status = 'OK'", con=oracle_conn_tai))

            df_wafer_parts.append(pd.read_sql(
                "SELECT rmc.subsn as SN, CASE WHEN c.material_category IS NOT NULL THEN c.material_category ELSE material_property END AS WAFER_TYPE, ms.supplier_lot as WAFER "
                "FROM r_lot_matx rmc "
                "LEFT JOIN C_MAT_MATX c ON rmc.material = c.material  "
                "LEFT JOIN R_MWC_MQSM ms ON rmc.lot_number = ms.lot_number and ms.is_active = 'Y'"
                "where (c.material_category IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' ) OR c.material_property IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' )) "
                f"AND rmc.subsn IN ({in_clause}) AND rmc.is_active='Y' AND rmc.status = 'OK'"
                "UNION ALL "
                "SELECT A.subsn as SN, CASE WHEN c.material_category IS NOT NULL THEN c.material_category ELSE material_property END AS WAFER_TYPE, ms.supplier_lot as WAFER "
                "FROM R_LOT_LOTX A "
                "LEFT JOIN r_lot_matx rmc ON A.SN=rmc.SN AND rmc.SUBSN='N/A'"
                "LEFT JOIN C_MAT_MATX c ON rmc.material = c.material "
                "LEFT JOIN R_MWC_MQSM ms ON rmc.lot_number = ms.lot_number and ms.is_active = 'Y'"
                "where (c.material_category IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' ) OR c.material_property IN('TIA','PICA','LaserA','PDA','PCBAA','DSP' )) "
                f"AND A.SUBSN IN ({in_clause})  AND rmc.is_active='Y' AND rmc.status = 'OK'", con=oracle_conn_tong))

            df_pn_parts.append(pd.read_sql(
                f"SELECT subsn AS SN, PART_NO FROM r_lot_lotx WHERE subsn IN ({in_clause})",
                con=oracle_conn_su))

        df_wafer = (pd.concat(df_wafer_parts, ignore_index=True)
                    if df_wafer_parts else pd.DataFrame(columns=['SN', 'WAFER', 'WAFER_TYPE']))
        df_pn = (pd.concat(df_pn_parts, ignore_index=True)
                 if df_pn_parts else pd.DataFrame(columns=['SN', 'PART_NO']))
        print(df_wafer)
        print(df_pn)
        df_merged = df_ms.merge(df_pn, on='SN', how='left') \
                         .merge(df_wafer, on='SN', how='left')

        for col in df_merged.select_dtypes(include=['object']).columns:
            df_merged[col] = df_merged[col].map(
                lambda v: v.replace('\x00', '') if isinstance(v, str) else v
            )

        df_merged.to_sql(
            name='analyze_prep',
            con=engine_pg,
            schema='public',
            if_exists='append',
            index=False,
            method='multi',
            chunksize=1000
        )
        # === 以上保持不变 ===

    # 推进水位到时间窗结束（不再用 last_id）
    last_time = window_end
    last_id = 0  # 形式上保留，但不再参与筛选
    with open(WATERMARK_FILE, 'w') as f:
        f.write(f"{last_time.isoformat()},{last_id}")

    print(f"窗口完成：{window_start} → {window_end}，是否有数据：{had_any}")

    # 按需等待后再抓下一窗（保持你原有的节奏）
    print('idle...')
    time.sleep(60)
    print('awake')
    flag = False

# 关闭连接
cursor.close()
mssql_conn.close()
oracle_conn.close()
engine_pg.dispose()

print("处理完成，所有数据按时间连贯批次写入 PostgreSQL。")
