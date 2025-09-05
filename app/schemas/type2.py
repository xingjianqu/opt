# app/schemas/type2.py
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime

ALLOWED_TYPES = {"机台", "工单", "通道", "日期", "人员", "wafer", "Fiber"}

class FactorItem(BaseModel):
    station: str               # 每个因子的工站（单选）
    parameter_type: str        # 每个因子的参数类型（ItemName）

class Type2Payload(BaseModel):
    # 共享筛选
    type_choice: str           # x 轴类型
    start_date: str
    end_date: str
    part_no: str               # 必填（260/262/280 开头）
    sites: Optional[List[str]] = None
    filter_outliers: bool = False

    # 其他（保持与 type1 一致）
    workorders: List[str] = Field(default_factory=list, max_items=10)
    machines:  List[str] = Field(default_factory=list, max_items=10)   # Host_Name
    channels:  List[int]  = Field(default_factory=list)
    wafer_types: List[str] = Field(default_factory=list)               # 可选，若页面用到
    temps: List[str] = Field(default_factory=list)                     # 可选，若页面用到

    # 关键：因子列表（2～5 个）
    factors: List[FactorItem] = Field(min_items=2, max_items=5)

    @field_validator("type_choice")
    @classmethod
    def _check_type_choice(cls, v: str) -> str:
        if v not in ALLOWED_TYPES:
            raise ValueError(f"非法类型: {v}，必须是 {ALLOWED_TYPES}")
        return v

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
        if len(self.factors) < 2 or len(self.factors) > 5:
            raise ValueError("因子数量必须为 2～5 个")
        # 防御性校验
        for i, f in enumerate(self.factors, 1):
            if not f.station.strip():
                raise ValueError(f"工站{i}不能为空")
            if not f.parameter_type.strip():
                raise ValueError(f"参数类型{i}不能为空")
        return self
