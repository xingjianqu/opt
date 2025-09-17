# app/schemas/type2.py
from __future__ import annotations

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from pydantic import BaseModel, Field, conint, field_validator, model_validator


# 与前端/单因子保持一致的“类型”枚举
_ALLOWED_TYPES = {"机台", "工单", "通道", "日期", "人员", "wafer", "Fiber"}


class FactorSpec(BaseModel):
    """单个因子：工站 + 参数类型"""
    station: str
    parameter_type: str

    @field_validator("station", "parameter_type")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("station/parameter_type 不能为空")
        return v


class MultiFactorPayload(BaseModel):
    """
    多因子专用 Payload（独立于 type1，不继承 Type1Payload）：
      - 公共筛选项与命名与单因子保持一致，确保前端 payload 无缝复用
      - 多因子：factor_count(2~5) + factors[{station, parameter_type}]
      - 校验：
          * 物料号前缀必须为 260/262/280
          * 日期格式 YYYY-MM-DD；窗口 ≤ 31 天，且 start ≤ end
          * type_choice 的联动必选项（BY 人员不要求工站）
          * factors 长度 = factor_count，且（station, parameter_type）不得重复
    """
    # —— 横轴类型（必选） ——
    type_choice: str

    # —— 基础筛选（与单因子字段对齐） ——
    part_no: str
    start_date: str  # 'YYYY-MM-DD'
    end_date: str    # 'YYYY-MM-DD'
    sites: List[str] = Field(default_factory=list)

    # —— 可选过滤 ——（命名与前端/单因子一致）
    workorders: List[str] = Field(default_factory=list)
    machines: List[str] = Field(default_factory=list)
    channels: List[int] = Field(default_factory=list)
    wafer_types: List[str] = Field(default_factory=list)
    operators: List[str] = Field(default_factory=list)
    temps: List[str] = Field(default_factory=list)  # 例: ["25.000","55.000"]
    filter_outliers: bool = False

    # —— 多因子 ——
    factor_count: conint(ge=2, le=5)
    factors: List[FactorSpec]

    # -------------------- 字段级校验 --------------------

    @field_validator("type_choice")
    @classmethod
    def _type_choice_ok(cls, v: str) -> str:
        v = (v or "").strip()
        if v not in _ALLOWED_TYPES:
            raise ValueError(f"type_choice 需为 {_ALLOWED_TYPES}")
        return v

    @field_validator("part_no")
    @classmethod
    def _part_prefix_ok(cls, v: str) -> str:
        v = (v or "").strip()
        if not (v.startswith("260") or v.startswith("262") or v.startswith("280")):
            raise ValueError("part_no 必须以 260/262/280 开头")
        return v

    @field_validator("start_date", "end_date")
    @classmethod
    def _date_format_ok(cls, v: str) -> str:
        # 与单因子一致：使用 YYYY-MM-DD 字符串
        datetime.strptime(v, "%Y-%m-%d")
        return v

    # -------------------- 模型级校验 --------------------

    @model_validator(mode="after")
    def _cross(self) -> "MultiFactorPayload":
        # 日期窗口校验（含起止顺序）
        sd = datetime.strptime(self.start_date, "%Y-%m-%d")
        ed = datetime.strptime(self.end_date, "%Y-%m-%d")
        if ed < sd:
            raise ValueError("end_date 必须 ≥ start_date")
        if (ed - sd).days > 31:
            raise ValueError("时间范围不得超过 31 天")

        # type_choice 联动必填（与单因子保持一致；BY 人员不要求工站）
        t = self.type_choice
        if t == "工单" and not self.workorders:
            raise ValueError("BY 工单 必须选择 workorders")
        if t == "机台" and not self.machines:
            raise ValueError("BY 机台 必须选择 machines")
        if t == "通道" and not self.channels:
            raise ValueError("BY 通道 必须选择 channels")
        if t == "wafer" and not self.wafer_types:
            raise ValueError("BY wafer 至少选择 1 个 wafer_types")
        if t == "人员" and not self.operators:
            raise ValueError("BY 人员 必须选择 operators")

        # 多因子一致性：数量 & 去重
        if len(self.factors) != int(self.factor_count):
            raise ValueError(f"factors 长度必须等于 factor_count（当前 factor_count={self.factor_count}, 实际={len(self.factors)}）")
        seen: set[Tuple[str, str]] = set()
        for f in self.factors:
            key = (f.station.strip(), f.parameter_type.strip())
            if key in seen:
                raise ValueError(f"factors 存在重复项: {key}")
            seen.add(key)

        return self
