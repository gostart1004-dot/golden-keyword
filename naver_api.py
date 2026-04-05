import hashlib
import hmac
import base64
import time
import requests
from typing import Optional


class NaverSearchAdAPI:
    """네이버 검색광고 API - 키워드 검색량 조회"""

    def __init__(self, config):
        self.config = config
        self.base_url = config.base_url

    def _generate_signature(self, timestamp: str, method: str, uri: str) -> str:
        message = f"{timestamp}.{method}.{uri}"
        secret = self.config.secret_key.encode("utf-8")
        hash_obj = hmac.new(secret, message.encode("utf-8"), digestmod=hashlib.sha256)
        return base64.b64encode(hash_obj.digest()).decode()

    def _get_headers(self, method: str, uri: str) -> dict:
        timestamp = str(int(time.time() * 1000))
        return {
            "Content-Type": "application/json; charset=UTF-8",
            "X-Timestamp": timestamp,
            "X-API-KEY": self.config.access_license,
            "X-Customer": str(self.config.customer_id),
            "X-Signature": self._generate_signature(timestamp, method, uri),
        }

    def get_keyword_stats(self, keywords: list[str]) -> list[dict]:
        """키워드 검색량 조회 (최대 5개씩 배치)"""
        results = []
        for i in range(0, len(keywords), 5):
            batch = keywords[i : i + 5]
            batch_results = self._fetch_batch(batch)
            results.extend(batch_results)
            time.sleep(0.5)  # API 레이트 리밋 방지
        return results

    def _fetch_batch(self, keywords: list[str]) -> list[dict]:
        uri = "/keywordstool"
        hint = ",".join(keywords)
        params = {"hintKeywords": hint, "showDetail": "1"}
        headers = self._get_headers("GET", uri)

        try:
            resp = requests.get(
                self.base_url + uri, headers=headers, params=params, timeout=10
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as e:
            print(f"  [API 오류] {e}")
            return [{"keyword": kw, "error": str(e)} for kw in keywords]

        results = []
        keyword_list = data.get("keywordList", [])
        keyword_map = {item["relKeyword"]: item for item in keyword_list}

        for kw in keywords:
            item = keyword_map.get(kw)
            if not item:
                results.append({"keyword": kw, "pc_search": 0, "mobile_search": 0})
                continue

            pc = self._parse_count(item.get("monthlyPcQcCnt", 0))
            mobile = self._parse_count(item.get("monthlyMobileQcCnt", 0))
            results.append({"keyword": kw, "pc_search": pc, "mobile_search": mobile})

        return results

    def _parse_count(self, value) -> int:
        if isinstance(value, str):
            value = value.replace(",", "").replace(" ", "")
            if value in ("< 10", ""):
                return 5
        try:
            return int(value)
        except (ValueError, TypeError):
            return 0
