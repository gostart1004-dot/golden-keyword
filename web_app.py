import io
import os
from typing import Optional

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from config import Config
from keyword_analyzer import KeywordAnalyzer
from exporter import to_excel_bytes

app = FastAPI(title="황금 키워드 분석기")

# static 폴더가 있으면 마운트
if os.path.isdir("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")


class AnalyzeRequest(BaseModel):
    keywords: list[str]
    mode: str = "non_shopping"
    min_search: Optional[int] = None
    doc_ratio_max: float = 15.0
    scrape: bool = True
    # 프론트엔드에서 직접 입력한 API 키 (없으면 서버 env 사용)
    customer_id: str = ""
    access_license: str = ""
    secret_key: str = ""


def _build_config(req: AnalyzeRequest) -> Config:
    config = Config()
    if req.customer_id and req.access_license and req.secret_key:
        config.customer_id = req.customer_id
        config.access_license = req.access_license
        config.secret_key = req.secret_key
    return config


def _resolve_min_search(req: AnalyzeRequest) -> Optional[int]:
    if req.mode == "shopping":
        return 1000
    if req.mode == "non_shopping":
        return 200
    return req.min_search


def _run_analysis(req: AnalyzeRequest) -> list[dict]:
    config = _build_config(req)
    min_search = _resolve_min_search(req)
    analyzer = KeywordAnalyzer(
        config,
        doc_ratio_max=req.doc_ratio_max,
        min_search=min_search,
        logger=lambda *_: None,  # 웹에서는 print 억제
    )
    return analyzer.analyze(req.keywords, scrape=req.scrape)


@app.get("/", response_class=HTMLResponse)
async def root():
    html_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
    with open(html_path, encoding="utf-8") as f:
        return f.read()


@app.post("/api/analyze")
async def analyze(req: AnalyzeRequest):
    keywords = list(dict.fromkeys(kw.strip() for kw in req.keywords if kw.strip()))
    if not keywords:
        return {"error": "키워드가 없습니다.", "results": []}
    req.keywords = keywords
    results = _run_analysis(req)
    return {"results": results}


@app.post("/api/download")
async def download(req: AnalyzeRequest):
    keywords = list(dict.fromkeys(kw.strip() for kw in req.keywords if kw.strip()))
    req.keywords = keywords
    results = _run_analysis(req)
    excel_bytes = to_excel_bytes(results)
    return StreamingResponse(
        io.BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=golden_keywords.xlsx"},
    )
