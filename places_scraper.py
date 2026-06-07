"""
Google Places API (New) を使った口コミ収集モジュール
Places API (New) の Place Details で口コミを取得する
"""

import requests
from typing import Optional


class PlacesScraper:
    """Google Places API (New) で店舗情報・口コミを取得するクラス"""

    BASE_URL     = "https://places.googleapis.com/v1"
    TEXT_SEARCH  = f"{BASE_URL}/places:searchText"

    def __init__(self, api_key: str):
        self.api_key = api_key.strip()

    def _headers(self, field_mask: str) -> dict:
        """共通リクエストヘッダーを返す"""
        return {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": field_mask,
        }

    # ------------------------------------------------------------------
    # 店舗検索
    # ------------------------------------------------------------------
    def search_places(self, query: str, language: str = "ja") -> list[dict]:
        """
        キーワードで店舗を検索して候補リストを返す

        Returns:
            [{"place_id": str, "name": str, "address": str,
              "rating": float, "total_ratings": int}, ...]
        """
        payload = {
            "textQuery": query,
            "languageCode": language,
            "maxResultCount": 10,
        }
        field_mask = "places.id,places.displayName,places.formattedAddress,places.rating,places.userRatingCount"

        resp = requests.post(
            self.TEXT_SEARCH,
            json=payload,
            headers=self._headers(field_mask),
            timeout=10,
        )

        if resp.status_code == 403:
            raise ValueError(f"APIキーが無効またはPlaces API (New)が未有効化です: {resp.text}")
        if resp.status_code != 200:
            raise ValueError(f"APIエラー ({resp.status_code}): {resp.text}")

        data = resp.json()
        results = []
        for p in data.get("places", []):
            raw_id = p.get("id", "")
            results.append({
                "place_id":      raw_id,
                "name":          p.get("displayName", {}).get("text", ""),
                "address":       p.get("formattedAddress", ""),
                "rating":        p.get("rating", 0.0),
                "total_ratings": p.get("userRatingCount", 0),
            })
        return results

    # ------------------------------------------------------------------
    # 口コミ取得
    # ------------------------------------------------------------------
    def get_reviews(
        self,
        place_id: str,
        language: str = "ja",
        sort_by: str = "newest",
        max_reviews: int = 125,
    ) -> dict:
        """
        place_id を指定して店舗詳細と口コミを取得する

        Places API (New) の Place Details エンドポイントを使用。
        reviews フィールドで口コミを取得する（API仕様で最大5件）。

        Args:
            place_id   : Google Places の place_id (例: "ChIJ...")
            language   : 取得言語
            sort_by    : "newest" | "most_relevant"（未使用、API仕様上並び替え不可）
            max_reviews: 取得最大数（API上限は5件）

        Returns:
            {
                "name": str, "address": str,
                "rating": float, "total_ratings": int,
                "reviews": [{"author", "rating", "text", "time", "relative_time"}, ...]
            }
        """
        # Place Details のURL: /v1/places/{place_id}
        url = f"{self.BASE_URL}/places/{place_id}"

        field_mask = "displayName,formattedAddress,rating,userRatingCount,reviews"

        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": field_mask,
        }

        params = {"languageCode": language}

        print(f"[DEBUG] GET {url}")
        resp = requests.get(url, headers=headers, params=params, timeout=10)
        print(f"[DEBUG] status: {resp.status_code}")
        print(f"[DEBUG] body: {resp.text[:500]}")

        if resp.status_code == 403:
            raise ValueError(f"APIキーが無効またはPlaces API (New)が未有効化です")
        if resp.status_code == 404:
            raise ValueError(f"店舗が見つかりません (place_id: {place_id})")
        if resp.status_code != 200:
            raise ValueError(f"APIエラー ({resp.status_code}): {resp.text[:200]}")

        data = resp.json()

        store_name    = data.get("displayName", {}).get("text", "")
        store_address = data.get("formattedAddress", "")
        store_rating  = data.get("rating", 0.0)
        store_total   = data.get("userRatingCount", 0)

        reviews_raw = data.get("reviews", [])
        reviews = []

        for r in reviews_raw:
            # テキスト
            text_obj = r.get("text", {})
            text = text_obj.get("text", "").strip() if isinstance(text_obj, dict) else str(text_obj).strip()
            if not text:
                continue

            # 評価
            raw_rating = r.get("rating", 3)
            try:
                rating = max(1, min(5, int(raw_rating)))
            except (TypeError, ValueError):
                rating = 3

            # 投稿者
            author = r.get("authorAttribution", {}).get("displayName", "匿名")

            # 日時
            publish_time = r.get("publishTime", "")
            time_str = publish_time[:16].replace("T", " ") if publish_time else ""
            relative = r.get("relativePublishTimeDescription", "")

            reviews.append({
                "author":        author,
                "rating":        rating,
                "text":          text,
                "time":          time_str,
                "relative_time": relative,
            })

            if len(reviews) >= max_reviews:
                break

        return {
            "name":          store_name,
            "address":       store_address,
            "rating":        store_rating,
            "total_ratings": store_total,
            "reviews":       reviews,
        }

    # ------------------------------------------------------------------
    # APIキー検証
    # ------------------------------------------------------------------
    def validate_key(self) -> tuple[bool, str]:
        """
        APIキーと Places API (New) の有効性を確認する

        Returns:
            (is_valid: bool, message: str)
        """
        try:
            payload = {"textQuery": "test", "maxResultCount": 1}
            field_mask = "places.id"
            resp = requests.post(
                self.TEXT_SEARCH,
                json=payload,
                headers=self._headers(field_mask),
                timeout=8,
            )
            if resp.status_code == 403:
                msg = resp.json().get("error", {}).get("message", resp.text)
                return False, f"Places API (New) が有効化されていないか、キーが無効です: {msg}"
            if resp.status_code == 200:
                return True, "APIキーは有効です（Places API (New) 接続確認済み）"
            return False, f"予期しないレスポンス ({resp.status_code}): {resp.text[:100]}"
        except requests.exceptions.ConnectionError:
            return False, "ネットワークに接続できません"
        except Exception as e:
            return False, f"確認中にエラーが発生しました: {e}"
