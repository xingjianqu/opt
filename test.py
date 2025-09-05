import pymssql
from collections import defaultdict
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import psycopg2

class SingleFactorTest:
    def __init__(
        self,
        categories: str = None,
        region: str = None,
        unique_id: str = None,
        is_filter: bool = None,
        filter_range = None,      # 建议用: tuple 或 list，根据实际需要
        station: str = None,
        time_start: str = None,   # 或 datetime.datetime
        time_end: str = None,     # 或 datetime.datetime
        work_order: str = None,
        temp: float = None,
        channel: str = None,
        parameter: str = None
    ):
        self.categories = categories
        self.region = region
        self.unique_id = unique_id
        self.is_filter = is_filter
        self.filter_range = filter_range
        self.station = station
        self.time_start = time_start
        self.time_end = time_end
        self.work_order = work_order
        self.temp = temp
        self.channel = channel
        self.parameter = parameter

    def __repr__(self):
        return (
            f"SingleFactorTest("
            f"categories={self.categories}, region={self.region}, unique_id={self.unique_id}, "
            f"is_filter={self.is_filter}, filter_range={self.filter_range}, station={self.station}, "
            f"time_start={self.time_start}, time_end={self.time_end}, work_order={self.work_order}, "
            f"temp={self.temp}, channel={self.channel})"
        )
    def set_categories(self, cat):
        self.categories = cat

    def set_region(self, reg):
        self.region = reg

    def set_unique_id(self, unique_id):
        self.unique_id = unique_id

    def set_is_filter(self, is_filter):
        self.is_filter = is_filter

    def set_filter_range(self, filter_range):
        if self.is_filter:
            self.filter_range = filter_range

    def set_station(self, station):
        self.station = station

    def set_time_start(self, time_start):
        self.time_start = time_start

    def set_time_end(self, time_end):
        self.time_end = time_end

    def set_work_order(self, work_order):
        self.work_order = work_order

    def set_temp(self, temp):
        self.temp = temp

    def set_channel(self, channel):
        self.channel = channel

    def set_parameter(self, parameter):
        self.parameter = parameter

    def get_rows(self):
        conn = pymssql.connect(
            server='10.160.0.45',
            user='DBadmin',
            password='inno2011',
            database='OpticalBox'
        )

        fields = [
            "UniqueID", "SN", "Station",  "WorkOrder", "Operator", "[Temp(C)]", "Channel",f"{self.parameter}","CreatTime"
        ]
        #field_b) AS FiberNo",
        select_clause = ", ".join(fields)
        sql = f"SELECT TOP 1000 {select_clause} FROM Optical_TestData WHERE 1=1"
        params = []

        # 添加筛选条件

        if self.unique_id:
            sql += " AND UniqueID LIKE %s"
            params.append(f"%{self.unique_id}%")

        if self.filter_range:
            # 假设数据库里的范围字段叫 filter_value
            sql += " AND filter_value BETWEEN %s AND %s"
            params.extend(self.filter_range)
        if self.station:
            sql += " AND Station = %s"
            params.append(self.station)
        if self.time_start:
            sql += " AND CreatTime >= %s"
            params.append(self.time_start)
        if self.time_end:
            sql += " AND CreatTime <= %s"
            params.append(self.time_end)
        if self.work_order:
            sql += " AND WorkOrder = %s"
            params.append(self.work_order)

        if self.channel:
            sql += " AND Channel = %s"
            params.append(self.channel)
        print(sql)

        cursor = conn.cursor()
        cursor.execute(sql, params)
        rows = cursor.fetchall()  # 返回二维数组
        cursor.close()
        conn.close()
        return rows



    def draw(self,res):
        df = pd.DataFrame(
            [(k, v) for k, values in res.items() for v in values],
            columns=['group', 'value']
        )

        plt.figure(figsize=(14, 10))
        sns.boxplot(x='group', y='value', data=df, width=0.6, color='lightgray')
        sns.stripplot(x='group', y='value', data=df, color='blue', alpha=0.7, jitter=True)
        plt.title('Boxplot with Data Points')
        plt.show()

def get_rows():
        # conn = pymssql.connect(
        #     server='10.160.0.45',
        #     user='DBadmin',
        #     password='inno2011',
        #     database='OpticalBox'
        # )
        # cursor = conn.cursor()
        conn = psycopg2.connect(
            dbname="dm_td",
            user="wedata_it.szos_lei.ren",
            password="Wedata@2024",
            host="10.165.2.70",
            port=11345
        )
        cursor = conn.cursor()
        #'人员', 'wire bond  wire pull(g)', '2025-01-01 00:00:00', '2025-01-01 10:00:00'
        cursor.execute('''SELECT "Operator" AS type_category,"ItemVal" FROM analyze_prep WHERE "ItemName" = 'RL(dB)' AND "EndTime" BETWEEN '2025-01-01 00:00:00' AND '2025-01-02 10:00:00' ''')
        rows = cursor.fetchall()
        result = defaultdict(list)
        print(rows)

        for row in rows:
            item = row[0]
            value = row[1]
            result[item].append(value)
        print(result)


        cursor.close()
        conn.close()
        return result

def draw(res):
        df = pd.DataFrame(
        [(k, v) for k, values in res.items() for v in values],
        columns=['group', 'value']
        )

        plt.figure(figsize=(14, 10))
        sns.boxplot(x='group', y='value', data=df, width=0.6, color='lightgray')
        sns.stripplot(x='group', y='value', data=df, color='blue', alpha=0.7, jitter=True)
        plt.title('Boxplot with Data Points')
        plt.show()

draw(get_rows())
