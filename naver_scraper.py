import re
import time
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

DEFAULT_DELAY = 1.2

# data-block-id 패턴 → 섹션 이름 매핑
BLOCK_ID_MAP = {
    "ugc/prs_template_v2_ugc_default":        "인기글",       # 블로그/카페 인기글 ← 핵심
    "ugc/prs_template_v2_ugc_powercontents":  "파워콘텐츠",   # 브랜드/광고성
    "ugc/prs_template_ugc_influencer":        "인플루언서",
    "web/prs_template_v2_web_basic":          "웹사이트",
    "news/prs_template_v2_news":              "뉴스",
    "kin/prs_template_v2_kin":                "지식iN",
    "clip/prs_template_v2_clip":              "클립",
    "video/prs_template_v2_video":            "동영상",
    "image/prs_template_v2_image":            "이미지",
    "review/prs_template_v2_review":          "리뷰",
    "qra/prs_template_qra":                   "질문답변",
    "cafe/":                                  "카페",
}

# data-meta-ssuid → 섹션 이름 폴백
SSUID_MAP = {
    "web":          "웹사이트",
    "news":         "뉴스",
    "kin":          "지식iN",
    "clip":         "클립",
    "video":        "동영상",
    "image":        "이미지",
    "review":       "리뷰",
    "qra":          "질문답변",
    "cafe":         "카페",
    "intentblock":  "인기글",   # UGC intentblock = 인기글 계열
    "ldc":          "로컬",
    "ex_csa":       "지식스니펫",
}


def _resolve_section_name(block_id: str, ssuid: str) -> str:
    for prefix, name in BLOCK_ID_MAP.items():
        if block_id.startswith(prefix):
            return name
    return SSUID_MAP.get(ssuid, ssuid or "기타")


def get_blog_doc_count(keyword: str) -> int:
    """네이버 블로그 탭에서 문서 수 조회"""
    url = "https://search.naver.com/search.naver"
    try:
        resp = SESSION.get(url, params={"where": "blog", "query": keyword}, timeout=10)
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "lxml")

        # 방법 1: "총 N건" 패턴
        page_text = soup.get_text()
        m = re.search(r"총\s*([\d,]+)\s*건", page_text)
        if m:
            return int(m.group(1).replace(",", ""))

        # 방법 2: 숫자만 있는 em 태그
        for tag in soup.select("em, strong, span"):
            text = tag.get_text(strip=True).replace(",", "")
            if re.match(r"^\d{3,}$", text):
                val = int(text)
                if 100 <= val <= 100_000_000:
                    return val

    except requests.RequestException as e:
        print(f"\n  [오류-문서수] {keyword}: {e}")
    return 0


def get_cafe_section_rank(keyword: str) -> dict:
    """
    네이버 통합검색에서 인기글/카페 섹션 위치 확인
    반환:
      rank: 1(최상단 1/3), 2(중단), 3(하단), None(미발견)
      position: 섹션 순서 (1~)
      total_sections: 전체 섹션 수
      cafe_found: bool
      sections: 섹션명 리스트
    """
    url = "https://search.naver.com/search.naver"
    try:
        resp = SESSION.get(url, params={"query": keyword}, timeout=10)
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "lxml")
    except requests.RequestException as e:
        print(f"\n  [오류-카페순위] {keyword}: {e}")
        return {"rank": None, "position": None, "total_sections": 0, "cafe_found": False, "sections": []}

    main = soup.find(id="main_pack")
    if not main:
        return {"rank": None, "position": None, "total_sections": 0, "cafe_found": False, "sections": []}

    all_sections = main.find_all(["div", "section"], class_="sc_new")

    sections_named = []
    for s in all_sections:
        block_id = s.get("data-block-id", "")
        ssuid = s.get("data-meta-ssuid", "")
        if not block_id and not ssuid:
            continue
        name = _resolve_section_name(block_id, ssuid)
        sections_named.append(name)

    # 파워콘텐츠는 광고이므로 순위 계산에서 제외
    non_ad_sections = [n for n in sections_named if n not in ("파워콘텐츠", "인플루언서")]

    # 인기글 또는 카페 섹션 위치 찾기 (비광고 기준)
    target_names = {"인기글", "카페"}
    cafe_idx = None
    for i, name in enumerate(non_ad_sections):
        if name in target_names:
            cafe_idx = i
            break

    total = len(non_ad_sections)

    if cafe_idx is None:
        return {
            "rank": None,
            "position": None,
            "total_sections": total,
            "cafe_found": False,
            "sections": sections_named,
        }

    position = cafe_idx + 1
    ratio = position / total if total > 0 else 1

    if ratio <= 0.33:
        rank = 1
    elif ratio <= 0.66:
        rank = 2
    else:
        rank = 3

    return {
        "rank": rank,
        "position": position,
        "total_sections": total,
        "cafe_found": True,
        "sections": sections_named,
    }


def scrape_keyword(keyword: str, delay: float = DEFAULT_DELAY) -> dict:
    doc_count = get_blog_doc_count(keyword)
    time.sleep(delay)
    cafe_info = get_cafe_section_rank(keyword)
    time.sleep(delay)
    return {"doc_count": doc_count, **cafe_info}
