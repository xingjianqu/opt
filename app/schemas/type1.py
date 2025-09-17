# app/schemas/type1.py
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime

ALLOWED_TYPES = {"机台", "工单", "通道", "日期", "人员", "wafer", "Fiber"}
ALLOWED_WAFER_TYPES = {"TIA","PIC","Laser","PD","PCBA","DSP"}

class Type1Payload(BaseModel):
    # 必填
    type_choice: str                 # 机台/工单/通道/日期/人员/wafer/Fiber
    parameter_type: str              # 参数类型（ItemName）
    start_date: str                  # 'YYYY-MM-DD' 或 'YYYY-MM-DD HH:MM:SS'
    end_date: str
    part_no: str                     # ★ 物料号必填
    station: str                     # ★ 工站必选（单选）

    # 其他可选筛选
    filter_outliers: bool = False
    sites: Optional[List[str]] = None
    workorders: List[str] = Field(default_factory=list, max_items=10)
    machines:  List[str] = Field(default_factory=list, max_items=10)   # Host_Name
    channels:  List[int]  = Field(default_factory=list)
    wafer_types: List[str] = Field(default_factory=list)
    temps: List[str] = Field(default_factory=list)
    operators: List[str] = Field(default_factory=list, max_items=10)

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

    @field_validator("wafer_types")
    @classmethod
    def _check_wafer_types(cls, v: List[str]) -> List[str]:
        if any(t not in ALLOWED_WAFER_TYPES for t in v):
            raise ValueError(f"wafer_types 仅支持 {ALLOWED_WAFER_TYPES}")
        return v

    @model_validator(mode="after")
    def _cross(self):
        def parse(s: str) -> datetime:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    return datetime.strptime(s, fmt)
                except Exception:
                    continue
            # 兼容 ISO
            return datetime.fromisoformat(s)

        ds = parse(self.start_date)
        de = parse(self.end_date)
        if de < ds:
            raise ValueError("结束时间必须不早于开始时间")
        if (de - ds).days > 31:
            raise ValueError("时间范围不得超过 31 天")
        # station 已设为必填类型 str，这里只做防御性空串校验
        if not self.station.strip():
            raise ValueError("工站不能为空")
        if not self.part_no.strip():
            raise ValueError("物料号不能为空")
        return self
