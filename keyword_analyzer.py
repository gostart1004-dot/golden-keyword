from naver_api import NaverSearchAdAPI
from naver_scraper import scrape_keyword
from config import Config


class KeywordAnalyzer:
    def __init__(self, config: Config, doc_ratio_max: float = 15.0, min_search: int = None, logger=print):
        self.config = config
        self.doc_ratio_max = doc_ratio_max
        self.min_search = min_search
        self.api = NaverSearchAdAPI(config) if config.is_api_configured() else None
        self.log = logger

    def analyze(self, keywords: list[str], scrape: bool = True) -> list[dict]:
        results = []

        self.log("1단계: 검색량 조회 중...")
        if self.api:
            stats = self.api.get_keyword_stats(keywords)
        else:
            self.log("  [경고] API 미설정 - 검색량을 0으로 처리합니다.")
            stats = [{"keyword": kw, "pc_search": 0, "mobile_search": 0} for kw in keywords]

        stats_map = {s["keyword"]: s for s in stats}

        self.log("\n2단계: 문서수 조회 및 필터링 중...")
        for i, keyword in enumerate(keywords, 1):
            self.log(f"  [{i}/{len(keywords)}] {keyword}")

            stat = stats_map.get(keyword, {"pc_search": 0, "mobile_search": 0})
            mobile_search = stat.get("mobile_search", 0)
            pc_search = stat.get("pc_search", 0)

            row = {
                "keyword": keyword,
                "mobile_search": mobile_search,
                "pc_search": pc_search,
                "doc_count": 0,
                "doc_ratio": 0.0,
                "pass_filter": False,
                "filter_reason": "",
                "cafe_found": False,
                "cafe_position": None,
                "total_sections": 0,
                "rank": None,
                "rank_label": "",
                "sections": "",
            }

            # 검색량 필터
            if self.min_search and mobile_search < self.min_search:
                row["filter_reason"] = f"검색량 부족 ({mobile_search} < {self.min_search})"
                self.log(f"-> 제외 (검색량 {mobile_search})")
                results.append(row)
                continue

            # 스크래핑 (문서수 + 카페 순위)
            if scrape:
                scrape_result = scrape_keyword(keyword)
                doc_count = scrape_result["doc_count"]
                doc_ratio = (doc_count / mobile_search) if mobile_search > 0 else 0

                row["doc_count"] = doc_count
                row["doc_ratio"] = round(doc_ratio, 2)
                row["cafe_found"] = scrape_result["cafe_found"]
                row["cafe_position"] = scrape_result.get("position")
                row["total_sections"] = scrape_result.get("total_sections", 0)
                row["sections"] = " > ".join(scrape_result.get("sections", []))

                # 문서 비율 필터
                if doc_ratio > self.doc_ratio_max:
                    row["filter_reason"] = f"문서비율 초과 ({doc_ratio:.1f} > {self.doc_ratio_max})"
                    self.log(f"-> 제외 (문서비율 {doc_ratio:.1f})")
                    results.append(row)
                    continue

                # 카페 순위 설정
                cafe_rank = scrape_result.get("rank")
                row["rank"] = cafe_rank
                row["rank_label"] = _rank_label(cafe_rank)

            row["pass_filter"] = True
            self.log(f"-> 통과 | 검색량:{mobile_search} | 문서비율:{row['doc_ratio']:.1f} | {row['rank_label']}")
            results.append(row)

        return results


def _rank_label(rank) -> str:
    if rank == 1:
        return "1순위 (황금)"
    elif rank == 2:
        return "2순위"
    elif rank == 3:
        return "3순위 (하단)"
    elif rank is None:
        return "카페 미노출"
    return ""
