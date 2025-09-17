# app/routers/analysis_type2.py
from __future__ import annotations

import time
import logging
from typing import List, Dict, Any

from fastapi import APIRouter, HTTPException

# 多因子请求体（继承自 Type1Payload）
from app.schemas.type2 import MultiFactorPayload

# 多因子服务：图表数据 & 明细表
from app.services import analysis_type_2 as svc

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/analysis/type2", tags=["analysis-type2"])


@router.post("/multiboxplot-data")
def multiboxplot_data(payload: MultiFactorPayload) -> Dict[str, Any]:
    """
    多因子箱型图数据接口
    - 横轴由 type_choice 决定（与单因子一致）
    - 返回每个因子的箱体五数、均值折线、按温度的散点集合
    - 多因子模式默认不返回/不绘制 USL/LSL
    """
    t0 = time.time()
    try:
        result: Dict[str, Any] = svc.generate_multi_boxplot_data(payload)
        if not result:
            return {
                "x_field": payload.type_choice,
                "categories": [],
                "params": [],
                "series": [],
                "elapsed_ms": int((time.time() - t0) * 1000),
            }
        result.setdefault("x_field", payload.type_choice)
        result["elapsed_ms"] = int((time.time() - t0) * 1000)
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("type2/multiboxplot-data failed: %s", e)
        raise HTTPException(status_code=500, detail=f"multiboxplot-data failed: {e}")


@router.post("/multi-table")
def multi_table(payload: MultiFactorPayload) -> List[Dict[str, Any]]:
    """
    多因子明细表接口
    - 在原有 WAFER_TYPE 透视基础上，追加 “ItemName(选中参数) → 列”，值为 ItemVal
    - 行键保持稳定（PART_NO, SN, WorkOrder, Station, Operator, Temp, CH, EndTime 等）
    - 列头建议使用 `工站::参数` 可读名
    """
    try:
        rows = svc.generate_multi_table_data(payload)
        return rows or []
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("type2/multi-table failed: %s", e)
        raise HTTPException(status_code=500, detail=f"multi-table failed: {e}")
