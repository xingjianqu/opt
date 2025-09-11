# app/schemas/type3.py
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime

class FactorSpec(BaseModel):
    station: str
    parameter_type: str

class Type3Payload(BaseModel):
    start_date: str
    end_date: str
    part_no: str
    sites: Optional[List[str]] = None
    filter_outliers: bool = False
    factors: List[FactorSpec] = Field(min_items=1, max_items=3)

    @field_validator("part_no")
    @classmethod
    def _check_part_no(cls, v: str) -> str:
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

        ds = parse(self.start_date)
        de = parse(self.end_date)
        if de < ds:
            raise ValueError("结束时间必须不早于开始时间")
        if (de - ds).days > 31:
            raise ValueError("时间范围不得超过 31 天")
        for f in self.factors:
            if not f.station.strip():
                raise ValueError("工站不能为空")
            if not f.parameter_type.strip():
                raise ValueError("参数类型不能为空")
        return self
