import io
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter


# 색상 정의
COLORS = {
    "gold": "FFD700",      # 1순위 - 황금
    "green": "90EE90",     # 2순위 - 통과
    "orange": "FFA500",    # 3순위 - 하단
    "red_light": "FFB6C1", # 필터 제외
    "gray": "D3D3D3",      # 카페 미노출
    "header": "4472C4",    # 헤더 배경
    "white": "FFFFFF",
}

COLUMNS = {
    "keyword":       ("키워드", 20),
    "mobile_search": ("모바일검색량", 12),
    "pc_search":     ("PC검색량", 10),
    "doc_count":     ("문서수", 12),
    "doc_ratio":     ("문서비율", 10),
    "pass_filter":   ("필터통과", 10),
    "filter_reason": ("제외사유", 25),
    "cafe_found":    ("카페섹션\n존재", 10),
    "cafe_position": ("카페위치\n(순서)", 10),
    "total_sections":("전체섹션수", 11),
    "rank":          ("순위", 8),
    "rank_label":    ("순위등급", 15),
    "sections":      ("섹션순서", 60),
}


def to_excel_bytes(results: list[dict]) -> bytes:
    """엑셀 파일을 bytes로 반환 (웹 다운로드용)"""
    buf = io.BytesIO()
    _write_excel(results, buf)
    return buf.getvalue()


def to_excel(results: list[dict], filepath: str):
    with open(filepath, "wb") as f:
        f.write(to_excel_bytes(results))


def _write_excel(results: list[dict], target):
    df = pd.DataFrame(results)
    cols = [c for c in COLUMNS if c in df.columns]
    df = df[cols]

    df.to_excel(target, index=False, sheet_name="황금키워드")

    if isinstance(target, io.BytesIO):
        target.seek(0)
        wb = load_workbook(target)
    else:
        wb = load_workbook(target)

    ws = wb["황금키워드"]
    _style_header(ws, cols)
    _style_rows(ws, results, cols)
    _set_column_widths(ws, cols)

    if isinstance(target, io.BytesIO):
        target.seek(0)
        target.truncate()
        wb.save(target)
    else:
        wb.save(target)


def _style_header(ws, cols):
    fill = PatternFill("solid", fgColor=COLORS["header"])
    font = Font(bold=True, color=COLORS["white"], size=10)
    align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin = Side(style="thin", color="AAAAAA")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col_idx, col_key in enumerate(cols, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.value = COLUMNS[col_key][0]
        cell.fill = fill
        cell.font = font
        cell.alignment = align
        cell.border = border

    ws.row_dimensions[1].height = 30


def _style_rows(ws, results: list[dict], cols: list[str]):
    thin = Side(style="thin", color="DDDDDD")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for row_idx, row in enumerate(results, 2):
        bg_color = _get_row_color(row)
        fill = PatternFill("solid", fgColor=bg_color)
        font = Font(size=10)
        align = Alignment(vertical="center")

        for col_idx, col_key in enumerate(cols, 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.fill = fill
            cell.font = font
            cell.alignment = align
            cell.border = border

            # 숫자 포맷
            if col_key in ("mobile_search", "pc_search", "doc_count"):
                cell.number_format = "#,##0"
            elif col_key == "doc_ratio":
                cell.number_format = "0.00"


def _get_row_color(row: dict) -> str:
    if not row.get("pass_filter"):
        return COLORS["red_light"]

    rank = row.get("rank")
    if rank == 1:
        return COLORS["gold"]
    elif rank == 2:
        return COLORS["green"]
    elif rank == 3:
        return COLORS["orange"]
    else:
        return COLORS["gray"]


def _set_column_widths(ws, cols: list[str]):
    for col_idx, col_key in enumerate(cols, 1):
        width = COLUMNS[col_key][1]
        ws.column_dimensions[get_column_letter(col_idx)].width = width
