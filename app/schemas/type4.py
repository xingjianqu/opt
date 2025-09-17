# app/schemas/type4.py
from pydantic import BaseModel, field_validator, model_validator
from pydantic import ConfigDict  # 新增
from typing import List, Optional
from datetime import datetime

class FactorSpec(BaseModel):
    station: str
    parameter_type: str

class Type4Payload(BaseModel):
    # 允许忽略前端发来的多余字段（例如旧页面遗留的 filter_outliers / channels 等）
    model_config = ConfigDict(extra='ignore')

    # 基本条件
    start_date: str
    end_date: str
    part_no: str
    sites: Optional[List[str]] = None

    # 兼容两种载荷：factors=[...] 或 x/y 分开传
    factors: Optional[List[FactorSpec]] = None
    x_factor: Optional[FactorSpec] = None
    y_factor: Optional[FactorSpec] = None

    @field_validator("part_no")
    @classmethod
    def check_part_no(cls, v: str):
        if not v:
            raise ValueError("part_no 不能为空")
        # 如果你不想强约束开头，可注释下一段
        if not (v.startswith("260") or v.startswith("262") or v.startswith("280")):
            raise ValueError("物料号必须以 260/262/280 开头")
        return v

    @model_validator(mode="after")
    def _normalize_and_check(self):
        """把 x_factor/y_factor 合并到 factors，并检查数量与时间范围。"""
        # 归一化 factors
        f = self.factors or []
        if not f and self.x_factor and self.y_factor:
            f = [self.x_factor, self.y_factor]
        if len(f) != 2:
            raise ValueError("需要提供两个因子（X 与 Y）。可使用 factors=[...2项] 或 x_factor/y_factor 方式。")
        self.factors = f

        # 时间检查（允许 'YYYY-MM-DD' 或 'YYYY-MM-DD HH:MM:SS'）
        def parse(s: str) -> datetime:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    return datetime.strptime(s, fmt)
                except Exception:
                    continue
            return datetime.fromisoformat(s)

        ds = parse(self.start_date)
        de = parse(self.end_date)
        if de < ds:
            raise ValueError("结束时间必须不早于开始时间")
        if (de - ds).days > 31:
            raise ValueError("时间范围不得超过 31 天")
        return self
