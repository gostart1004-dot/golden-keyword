#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
"""
네이버 황금 키워드 분석기
- 네이버 검색광고 API로 검색량 조회
- 문서수/문서비율 필터링
- 카페/인기글 섹션 위치로 순위 결정
- Excel 결과 저장 (색상 코딩)
"""
import argparse
import sys
from config import Config
from keyword_analyzer import KeywordAnalyzer
from exporter import to_excel


def parse_args():
    parser = argparse.ArgumentParser(
        description="네이버 황금 키워드 분석기",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
사용 예시:
  # 키워드 직접 입력 (쇼핑 기준)
  python main.py --mode shopping

  # 파일에서 키워드 로드 (커스텀 기준)
  python main.py -f keywords.txt --min-search 300 --doc-ratio-max 20

  # 스크래핑 없이 검색량만 조회
  python main.py -k 부업 재테크 투잡 --no-scrape

순위 기준:
  1순위 (황금): 검색 결과 최상단에 카페/인기글 섹션
  2순위:        검색 결과 중단에 카페/인기글 섹션
  3순위:        검색 결과 하단에 카페/인기글 섹션
  카페 미노출:  카페/인기글 섹션 없음
""",
    )
    parser.add_argument("--keywords", "-k", nargs="+", help="분석할 키워드 (공백 구분)")
    parser.add_argument("--file", "-f", help="키워드 파일 (한 줄에 키워드 하나)")
    parser.add_argument(
        "--mode", "-m",
        choices=["shopping", "non_shopping", "custom"],
        default="custom",
        help="쇼핑(1000건↑) / 비쇼핑(200건↑) / 커스텀 직접 설정 (기본: custom)",
    )
    parser.add_argument("--min-search", type=int, help="최소 모바일 검색량 (--mode custom 시 사용)")
    parser.add_argument("--doc-ratio-max", type=float, default=15.0, help="문서 비율 최대값 (기본: 15)")
    parser.add_argument("--output", "-o", default="golden_keywords.xlsx", help="출력 Excel 파일명")
    parser.add_argument("--no-scrape", action="store_true", help="스크래핑 생략 (검색량만 조회)")
    parser.add_argument("--delay", type=float, default=1.2, help="스크래핑 요청 간격 초 (기본: 1.2)")
    return parser.parse_args()


def load_keywords(args) -> list[str]:
    if args.keywords:
        return args.keywords

    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip()]

    print("키워드를 입력하세요 (한 줄에 하나, 빈 줄 입력 시 완료):")
    keywords = []
    while True:
        try:
            line = input().strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            break
        keywords.append(line)
    return keywords


def resolve_min_search(args) -> int | None:
    if args.mode == "shopping":
        return 1000
    elif args.mode == "non_shopping":
        return 200
    else:
        return args.min_search  # None이면 검색량 필터 없음


def main():
    args = parse_args()
    keywords = load_keywords(args)

    if not keywords:
        print("오류: 키워드가 없습니다.")
        sys.exit(1)

    keywords = list(dict.fromkeys(keywords))  # 중복 제거 (순서 유지)
    min_search = resolve_min_search(args)

    config = Config()
    if not config.is_api_configured():
        print("[주의] .env 파일에 API 키가 설정되지 않았습니다.")
        print("       검색량 조회 없이 스크래핑만 진행합니다.\n")

    print(f"\n{'='*50}")
    print(f" 황금 키워드 분석기")
    print(f"{'='*50}")
    print(f" 키워드 수:    {len(keywords)}개")
    print(f" 최소 검색량:  {min_search if min_search else '제한없음'}")
    print(f" 문서비율 MAX: {args.doc_ratio_max}")
    print(f" 스크래핑:     {'아니오' if args.no_scrape else '예'}")
    print(f" 출력 파일:    {args.output}")
    print(f"{'='*50}\n")

    analyzer = KeywordAnalyzer(
        config,
        doc_ratio_max=args.doc_ratio_max,
        min_search=min_search,
    )
    # delay 주입
    import naver_scraper
    naver_scraper.DEFAULT_DELAY = args.delay

    results = analyzer.analyze(keywords, scrape=not args.no_scrape)

    to_excel(results, args.output)

    # 요약 출력
    passed = [r for r in results if r.get("pass_filter")]
    gold = [r for r in passed if r.get("rank") == 1]
    silver = [r for r in passed if r.get("rank") == 2]
    third = [r for r in passed if r.get("rank") == 3]
    no_cafe = [r for r in passed if r.get("rank") is None]
    filtered = [r for r in results if not r.get("pass_filter")]

    print(f"\n{'='*50}")
    print(f" 분석 결과 요약")
    print(f"{'='*50}")
    print(f" 전체:          {len(results)}개")
    print(f" 필터 통과:     {len(passed)}개")
    print(f"   ★ 1순위 황금: {len(gold)}개")
    print(f"   ✓ 2순위:      {len(silver)}개")
    print(f"   △ 3순위:      {len(third)}개")
    print(f"   - 카페미노출: {len(no_cafe)}개")
    print(f" 필터 제외:     {len(filtered)}개")
    print(f"{'='*50}")
    print(f" 결과 저장: {args.output}")
    print(f"{'='*50}\n")

    if gold:
        print("★ 황금 키워드 목록:")
        for r in gold:
            print(f"  - {r['keyword']} (검색량: {r['mobile_search']:,} | 문서비율: {r['doc_ratio']:.1f})")


if __name__ == "__main__":
    main()
