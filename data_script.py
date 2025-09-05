import pandas as pd
import urllib.parse
import oracledb
from sqlalchemy import create_engine

# --- 1. 建立数据库连接 ---
import pyodbc

conn_str = (
    'DRIVER={ODBC Driver 17 for SQL Server};'
    'SERVER=10.160.0.85,1433;'
    'DATABASE=iCoRDAppDB;'
    'UID=ATSUser;PWD=ats#inno2014;'
    'Connection Timeout=5;'
)
mssql_conn = pyodbc.connect(conn_str)



print('1')
# Oracle 连接 (使用 oracledb thin 模式，无需额外客户端)
oracle_conn = oracledb.connect(
    user='OpticalMES',
    password='OPMES202312',
    dsn='10.160.1.49:1521/ORCL'
)
print('2')
# PostgreSQL 连接 (使用 SQLAlchemy + psycopg2)
user = 'wedata_it.szos_lei.ren'
password = 'Wedata@2024'
host = '10.165.2.70'
port = 11345
db   = 'dm_td'

pwd_quoted = urllib.parse.quote_plus(password)  # 会把 '@' 转成 '%40'
uri = f"postgresql+psycopg2://{user}:{pwd_quoted}@{host}:{port}/{db}"
engine_pg = create_engine(uri)
print('3')
# --- 2. 预加载 Oracle 映射表 ---

# Oracle 表1：包含 sn 和 wafer 字段
df_pn = pd.read_sql(
    "SELECT SUPPLIER_LOT as WAFER , subsn as SN FROM R_MAT_COCW rmc WHERE rmc.MATERIAL_CATEGORY ='CHIP'",
    con=oracle_conn
)
# Oracle 表2：包含 sn 和 part_no 字段
df_wafer = pd.read_sql(
    "SELECT subsn AS SN, PART_NO FROM r_lot_lotx",
    con=oracle_conn
)

# --- 3. 分批读取 SQL Server，合并并写入 PostgreSQL ---

cursor = mssql_conn.cursor()
# 确保顺序可控，比如按 SN 排序
cursor.execute("SELECT TOP (20000) * FROM [iCoRDAppDB].[dbo].[GlbAppTestRec] A WITH(NOLOCK) INNER JOIN [iCoRDAppDB].[dbo].[GlbAppTestData] B WITH(NOLOCK)  ON   A.ID =B.TestID where end_time >= '2025-01-01 00:00:00' ORDER BY  End_Time ASC")
batch_size = 10000 # 每批读取 10000 行
# 取出列名（原始大写或混合）
columns = [col[0] for col in cursor.description]
# 为了方便，我们全都转小写
columns = [c for c in columns]
while True:
    rows = cursor.fetchmany(batch_size)
    if not rows:
        break

    # 转为 DataFrame
        # 1) 用列名创建 DataFrame
    df_ms = pd.DataFrame.from_records(rows, columns=columns)
    df_ms = df_ms.loc[:, ~df_ms.columns.duplicated()]

    # 确保 SN 字段为字符串
    df_ms['SN'] = df_ms['SN'].astype(str)

    # 合并 pn、wafer
    df_merged = (
        df_ms
        .merge(df_pn, on='SN', how='left')
        .merge(df_wafer, on='SN', how='left')
    )

    # 写入 PostgreSQL 新表（如不存在，会自动创建；否则 append）
    df_merged.to_sql(
        name='analyze_prep',
        con=engine_pg,
        if_exists='append',
        index=False,
        method='multi',       # 多行插入加速
        chunksize=1000        # 分批写入
    )

# --- 4. 关闭连接 ---
cursor.close()
mssql_conn.close()
oracle_conn.close()
engine_pg.dispose()

print("数据迁移完成，已写入 PostgreSQL 的 new_table 表。")
