"""
データ管理モジュール
口コミデータのCRUD・CSV入出力を担当する
"""

import csv
import json
import os
from datetime import datetime
from typing import Optional


class DataManager:
    """口コミデータの保存・読み込みを管理するクラス"""

    FIELDNAMES = ["id", "date", "store_name", "reviewer", "rating", "text",
                  "sentiment", "sentiment_score", "reply", "tags"]

    def __init__(self, data_dir: str = "."):
        self.data_dir = data_dir
        self.reviews: list[dict] = []
        self._next_id = 1

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def add_review(
        self,
        text: str,
        rating: int,
        store_name: str = "",
        reviewer: str = "匿名",
        sentiment: str = "neutral",
        sentiment_score: float = 0.0,
        reply: str = "",
        tags: str = "",
        date: Optional[str] = None,
    ) -> dict:
        """口コミを追加してdictを返す"""
        review = {
            "id": self._next_id,
            "date": date or datetime.now().strftime("%Y-%m-%d %H:%M"),
            "store_name": store_name,
            "reviewer": reviewer,
            "rating": rating,
            "text": text,
            "sentiment": sentiment,
            "sentiment_score": sentiment_score,
            "reply": reply,
            "tags": tags,
        }
        self.reviews.append(review)
        self._next_id += 1
        return review

    def update_reply(self, review_id: int, reply: str) -> bool:
        """指定IDの口コミに返信文を設定する"""
        for review in self.reviews:
            if review["id"] == review_id:
                review["reply"] = reply
                return True
        return False

    def delete_review(self, review_id: int) -> bool:
        """指定IDの口コミを削除する"""
        before = len(self.reviews)
        self.reviews = [r for r in self.reviews if r["id"] != review_id]
        return len(self.reviews) < before

    def get_review(self, review_id: int) -> Optional[dict]:
        """IDで口コミを取得する"""
        for r in self.reviews:
            if r["id"] == review_id:
                return r
        return None

    def clear(self):
        """全データをクリアする"""
        self.reviews = []
        self._next_id = 1

    # ------------------------------------------------------------------
    # CSV 入出力
    # ------------------------------------------------------------------
    def load_csv(self, filepath: str) -> tuple[int, list[str]]:
        """
        CSVファイルから口コミを読み込む

        Returns:
            (成功件数, エラーメッセージリスト)
        """
        errors = []
        count = 0

        try:
            with open(filepath, encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader, start=2):  # 2行目からデータ
                    try:
                        text = row.get("text") or row.get("口コミ") or row.get("レビュー", "")
                        if not text.strip():
                            continue

                        rating_raw = row.get("rating") or row.get("評価") or row.get("星", "3")
                        try:
                            rating = max(1, min(5, int(float(rating_raw))))
                        except (ValueError, TypeError):
                            rating = 3

                        self.add_review(
                            text=text.strip(),
                            rating=rating,
                            store_name=row.get("store_name") or row.get("店舗名", ""),
                            reviewer=row.get("reviewer") or row.get("投稿者", "匿名"),
                            date=row.get("date") or row.get("日付", ""),
                            tags=row.get("tags") or row.get("タグ", ""),
                        )
                        count += 1
                    except Exception as e:
                        errors.append(f"行{i}: {e}")
        except FileNotFoundError:
            errors.append(f"ファイルが見つかりません: {filepath}")
        except Exception as e:
            errors.append(f"読み込みエラー: {e}")

        return count, errors

    def save_csv(self, filepath: str) -> bool:
        """口コミデータをCSVに保存する"""
        try:
            with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=self.FIELDNAMES)
                writer.writeheader()
                writer.writerows(self.reviews)
            return True
        except Exception:
            return False

    def export_report(self, filepath: str, summary: dict) -> bool:
        """分析レポートをテキストファイルに出力する"""
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("=" * 50 + "\n")
                f.write("　　口コミ分析レポート\n")
                f.write(f"　　{datetime.now().strftime('%Y年%m月%d日 %H:%M')}\n")
                f.write("=" * 50 + "\n\n")

                f.write("【総合サマリー】\n")
                f.write(f"  口コミ総数　　: {summary.get('total', 0)} 件\n")
                f.write(f"  平均評価　　　: {summary.get('avg_rating', 0)} / 5.0\n")
                f.write(f"  ポジティブ　　: {summary.get('positive_count', 0)} 件"
                        f"（{summary.get('positive_rate', 0)}%）\n")
                f.write(f"  ネガティブ　　: {summary.get('negative_count', 0)} 件"
                        f"（{summary.get('negative_rate', 0)}%）\n")
                f.write(f"  ニュートラル　: {summary.get('neutral_count', 0)} 件\n\n")

                if summary.get("keywords"):
                    f.write("【頻出キーワード TOP10】\n")
                    for rank, (word, count) in enumerate(summary["keywords"], 1):
                        f.write(f"  {rank:2}. {word}（{count}回）\n")
                    f.write("\n")

                f.write("【口コミ一覧】\n")
                for r in self.reviews:
                    f.write("-" * 40 + "\n")
                    f.write(f"  日時　　: {r['date']}\n")
                    f.write(f"  投稿者　: {r['reviewer']}\n")
                    f.write(f"  評価　　: {'★' * r['rating']}{'☆' * (5 - r['rating'])}\n")
                    sentiment_ja = {"positive": "ポジティブ",
                                    "negative": "ネガティブ",
                                    "neutral": "ニュートラル"}.get(r["sentiment"], "")
                    f.write(f"  感情　　: {sentiment_ja}\n")
                    f.write(f"  口コミ　: {r['text']}\n")
                    if r.get("reply"):
                        f.write(f"  返信文案:\n")
                        for line in r["reply"].split("\n"):
                            f.write(f"    {line}\n")
                    f.write("\n")

            return True
        except Exception:
            return False
