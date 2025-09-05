import os
import pandas as pd
import urllib.parse
import oracledb
from sqlalchemy import create_engine
import pyodbc
import time

# --- 配置参数 ---
MSSQL_CONN_STR = (
    'DRIVER={ODBC Driver 17 for SQL Server};'
    'SERVER=10.170.0.101,1433;'
    'DATABASE=iCoRDAppDB;'
    'UID=sa;PWD=TL-CN20-0071;'
    'Connection Timeout=5;'
)
ORACLE_DSN = '10.170.0.47:1521/ORCL'
ORACLE_USER = 'OpticalMES'
ORACLE_PWD  = 'OPMES202312'
PG_URI      = 'postgresql+psycopg2://wedata_it.szos_lei.ren:Wedata%402024@10.165.2.70:5432/dm_td'

BATCH_SIZE = 10000
WATERMARK_FILE = 'watermark_tonglin.txt'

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
oracle_conn = oracledb.connect(user=ORACLE_USER, password=ORACLE_PWD, dsn=ORACLE_DSN)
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
    sql = f"""
    SELECT TOP ({BATCH_SIZE}) *
    FROM [iCoRDAppDB].[dbo].[GlbAppTestRec] A WITH (NOLOCK)
    INNER JOIN [iCoRDAppDB].[dbo].[GlbAppTestData] B WITH (NOLOCK)
      ON A.ID = B.TestID
    WHERE (A.End_Time > ?) OR (A.End_Time = ? AND A.ID > ?)
    ORDER BY A.End_Time ASC, A.ID ASC
    """
    cursor.execute(sql, last_time, last_time, last_id)
    rows = cursor.fetchmany(BATCH_SIZE)
    if not rows:
        break

    if columns is None:
        columns = [c[0] for c in cursor.description]

    # 构建 DataFrame
    df_ms = pd.DataFrame.from_records(rows, columns=columns)
    df_ms = df_ms.loc[:, ~df_ms.columns.duplicated()]
    df_ms['SN'] = df_ms['SN'].astype(str)



    # 动态查询 Oracle 映射
    sn_list = df_ms['SN'].dropna().unique().tolist()
    print(sn_list)
    if sn_list:
        # 构造 IN 子句，避免在 f-string 中转义
        in_clause = ",".join("'" + sn.replace("'", "''") + "'" for sn in sn_list)
        print(in_clause)
        df_wafer = pd.read_sql(
            "SELECT subsn AS SN, SUPPLIER_LOT as WAFER FROM R_MAT_COCW WHERE subsn IN (" + in_clause + ")",
            con=oracle_conn
        )
        df_pn = pd.read_sql(
            "SELECT subsn AS SN, PART_NO FROM r_lot_lotx WHERE subsn IN (" + in_clause + ")",
            con=oracle_conn
        )
    else:
        df_pn = pd.DataFrame(columns=['SN','PART_NO'])
        df_wafer = pd.DataFrame(columns=['SN','WAFER'])

    print(df_pn)
    print(df_wafer)
    # 合并并写入 PostgreSQL
    df_merged = df_ms.merge(df_pn, on='SN', how='left') \
                     .merge(df_wafer, on='SN', how='left')

    for col in df_merged.select_dtypes(include=['object']).columns:
        df_merged[col] = df_merged[col].map(
            lambda v: v.replace('\x00', '') if isinstance(v, str) else v
        )

    df_merged.to_sql(
        name='analyze_prep_tonglin',
        con=engine_pg,
        schema='public',
        if_exists='append',
        index=False,
        method='multi',
        chunksize=1000
    )    # 更新高水位

    last_time = df_ms['End_Time'].max().to_pydatetime()  # pandas.Timestamp → datetime.datetime
    max_same_time = int(df_ms[df_ms['End_Time'] == last_time]['ID'].max())  # numpy → int
    last_id = max_same_time

    # 保存高水位
    with open(WATERMARK_FILE, 'w') as f:
        f.write(f"{last_time.isoformat()},{last_id}")

    print(last_time)

    print('idle...')
    time.sleep(120)
    print('awake')
    flag = False

# 关闭连接
cursor.close()
mssql_conn.close()
oracle_conn.close()
engine_pg.dispose()

print("处理完成，所有数据按时间连贯批次写入 PostgreSQL。")
