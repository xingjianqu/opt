# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.router.analysis_type1 import router as type1_router

app = FastAPI(title="Analysis Backend")   # ← 必须叫 app，且在模块顶层

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 本地调试先放开
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(type1_router)


@app.get("/ping")
def ping():
    return {"status": "ok"}

from app.router.analysis_type2 import router as type2_router
from app.router.analysis_type3 import router as type3_router
app.include_router(type2_router)
app.include_router(type3_router)
from app.router.analysis_type4 import router as type4_router
app.include_router(type4_router)