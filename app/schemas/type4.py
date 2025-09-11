# app/schemas/type4.py
from pydantic import BaseModel, field_validator, model_validator
from typing import List, Optional
from datetime import datetime

class FactorSpec(BaseModel):
    station: str
    parameter_type: str

class Type4Payload(BaseModel):
    # 时间 & 基本条件
    start_date: str
    end_date: str
    part_no: str
    sites: Optional[List[str]] = None

    # 恰好两个因子：一个做 X，一个做 Y
    factors: List[FactorSpec]

    @field_validator("part_no")
    @classmethod
    def check_part_no(cls, v: str):
        if not v:
            raise ValueError("part_no 不能为空")
        # 允许模糊，但必须以 260/262/280 开头（与既有页面一致）
        if not (v.startswith("260") or v.startswith("262") or v.startswith("280")):
            raise ValueError("物料号必须以 260/262/280 开头")
        return v

    @model_validator(mode="after")
    def _cross(self):
        def parse(s: str) -> datetime:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    return datetime.strptime(s, fmt)
                except Exception:
                    continue
            return datetime.fromisoformat(s)

        if len(self.factors) != 2:
            raise ValueError("factors 必须且只能有两个：X 与 Y")

        ds = parse(self.start_date)
        de = parse(self.end_date)
        if de < ds:
            raise ValueError("结束时间必须不早于开始时间")
        if (de - ds).days > 31:
            raise ValueError("时间范围不得超过 31 天")
        return self
