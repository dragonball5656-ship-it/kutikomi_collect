"""
感情分析・キーワード抽出モジュール
janome が利用可能な場合は形態素解析を使用し、
利用できない場合は簡易辞書ベースにフォールバックする
"""

import re
from collections import Counter
from typing import Tuple

# janome のインポート（オプション）
try:
    from janome.tokenizer import Tokenizer
    JANOME_AVAILABLE = True
except ImportError:
    JANOME_AVAILABLE = False


# ===== 感情辞書 =====
POSITIVE_WORDS = {
    "良い", "いい", "最高", "素晴らしい", "美味しい", "おいしい", "うまい",
    "丁寧", "親切", "快適", "清潔", "おすすめ", "満足", "好き", "嬉しい",
    "便利", "安い", "お得", "新鮮", "綺麗", "きれい", "感動", "また来たい",
    "リピート", "最良", "完璧", "上品", "豊富", "早い", "速い", "温かい",
    "あたたかい", "居心地", "楽しい", "おしゃれ", "ボリューム", "コスパ",
    "コスパ良", "スタッフ", "接客", "笑顔", "丁寧な", "誠実", "真摯",
    "好評", "絶品", "格別", "格安", "バリュー", "お手頃", "ヘルシー",
}

NEGATIVE_WORDS = {
    "悪い", "まずい", "不味い", "最悪", "ひどい", "汚い", "きたない",
    "遅い", "冷たい", "高い", "不満", "残念", "がっかり", "雑", "乱暴",
    "うるさい", "臭い", "くさい", "硬い", "かたい", "少ない", "狭い",
    "暗い", "混む", "混雑", "待つ", "待った", "無視", "無愛想", "態度",
    "クレーム", "問題", "エラー", "故障", "間違い", "不衛生", "異物",
    "虫", "カビ", "腐", "期限切れ", "古い", "古く", "失礼", "横柄",
    "適当", "いい加減", "不親切", "冷遇", "差別", "対応が悪",
}

# ストップワード（分析から除外する語）
STOP_WORDS = {
    "の", "に", "は", "を", "が", "で", "と", "も", "や", "な", "て",
    "た", "し", "い", "う", "え", "お", "か", "き", "く", "け", "こ",
    "さ", "す", "せ", "そ", "ない", "ある", "いる", "する", "なる",
    "こと", "もの", "ため", "よう", "から", "まで", "より", "ので",
    "だ", "です", "ます", "でし", "でも", "ただ", "また", "あと",
    "ここ", "それ", "これ", "あれ", "その", "この", "あの",
    "思い", "思う", "感じ", "感じる", "思っ", "感じ", "行き", "行っ",
    "来て", "来た", "使っ", "使い", "見て", "見た", "食べ", "食べた",
    "とても", "非常", "かなり", "少し", "ちょっと", "すごく", "まあ",
    "やや", "わりと", "結構",
}

# 返信テンプレート辞書
REPLY_TEMPLATES = {
    "positive": [
        "この度はご来店いただき、誠にありがとうございます。\n"
        "温かいお言葉をいただき、スタッフ一同大変励みになっております。\n"
        "またのご来店を心よりお待ち申し上げております。",

        "素晴らしいご評価をいただき、ありがとうございます。\n"
        "お客様にご満足いただけたこと、大変嬉しく思います。\n"
        "引き続き、より良いサービスの提供に努めてまいります。\n"
        "またのご利用をお待ちしております。",

        "ご来店いただきありがとうございます。\n"
        "お褒めの言葉をいただき、スタッフ一同大変喜んでおります。\n"
        "今後ともどうぞよろしくお願いいたします。",
    ],
    "negative": [
        "この度はご不便をおかけしてしまい、誠に申し訳ございません。\n"
        "いただいたご意見を真摯に受け止め、改善に努めてまいります。\n"
        "今後ともご指導のほど、よろしくお願いいたします。",

        "ご指摘いただきありがとうございます。\n"
        "お客様にご不満をおかけしてしまったこと、深くお詫び申し上げます。\n"
        "ご意見をもとにサービス向上に取り組んでまいりますので、\n"
        "ぜひ再度ご来店いただける機会をいただければ幸いです。",

        "この度はご不快な思いをさせてしまい、大変申し訳ございませんでした。\n"
        "頂戴したご意見を社内で共有し、再発防止に取り組んでまいります。\n"
        "引き続きご愛顧いただけますと幸いです。",
    ],
    "neutral": [
        "この度はご来店・ご利用いただき、誠にありがとうございます。\n"
        "貴重なご意見をお寄せいただき、感謝申し上げます。\n"
        "今後ともより良いサービスの提供に努めてまいります。\n"
        "またのご来店をお待ちしております。",

        "ご利用いただきありがとうございます。\n"
        "ご意見・ご感想をお聞かせいただき、ありがとうございます。\n"
        "いただいたフィードバックを参考に、サービス向上に努めてまいります。",
    ],
}

# キーワードに基づく返信カスタマイズ
KEYWORD_REPLY_HINTS = {
    "料理|食事|メニュー|味|食べ": "お料理に関するご意見をいただきありがとうございます。",
    "スタッフ|店員|接客|サービス|対応": "接客に関するご意見をいただきありがとうございます。",
    "清潔|衛生|汚|きれい|綺麗": "店内環境に関するご意見をいただきありがとうございます。",
    "価格|値段|料金|コスパ|高い|安い": "価格に関するご意見をいただきありがとうございます。",
    "待ち|待つ|時間|遅い|速い": "お待たせしてしまい、またはお時間に関するご意見をいただきありがとうございます。",
}


class ReviewAnalyzer:
    """口コミ分析クラス"""

    def __init__(self):
        self._tokenizer = None
        if JANOME_AVAILABLE:
            try:
                self._tokenizer = Tokenizer()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # 形態素解析 / トークン化
    # ------------------------------------------------------------------
    def tokenize(self, text: str) -> list[str]:
        """テキストをトークン（単語）のリストに分解する"""
        if self._tokenizer:
            tokens = []
            for token in self._tokenizer.tokenize(text):
                surface = token.surface
                part_of_speech = token.part_of_speech.split(",")[0]
                # 名詞・形容詞・動詞のみ抽出
                if part_of_speech in ("名詞", "形容詞", "動詞"):
                    if surface not in STOP_WORDS and len(surface) > 1:
                        tokens.append(surface)
            return tokens
        else:
            # janome が使えない場合：記号・スペースで分割し簡易フィルタ
            words = re.split(r"[\s、。！？!?,.，．]+", text)
            return [
                w for w in words
                if w and w not in STOP_WORDS and len(w) > 1
            ]

    # ------------------------------------------------------------------
    # 感情分析
    # ------------------------------------------------------------------
    def analyze_sentiment(self, text: str) -> Tuple[str, float]:
        """
        テキストの感情を分析する

        Returns:
            (sentiment, score)
            sentiment: "positive" | "negative" | "neutral"
            score    : -1.0 ～ 1.0（負=ネガティブ、正=ポジティブ）
        """
        pos_count = sum(1 for w in POSITIVE_WORDS if w in text)
        neg_count = sum(1 for w in NEGATIVE_WORDS if w in text)

        total = pos_count + neg_count
        if total == 0:
            return "neutral", 0.0

        score = (pos_count - neg_count) / total

        if score > 0.2:
            sentiment = "positive"
        elif score < -0.2:
            sentiment = "negative"
        else:
            sentiment = "neutral"

        return sentiment, round(score, 3)

    # ------------------------------------------------------------------
    # キーワード抽出
    # ------------------------------------------------------------------
    def extract_keywords(self, texts: list[str], top_n: int = 10) -> list[tuple]:
        """
        複数のテキストから頻出キーワードを抽出する

        Returns:
            [(word, count), ...] の上位 top_n 件
        """
        all_words = []
        for text in texts:
            all_words.extend(self.tokenize(text))

        counter = Counter(all_words)
        return counter.most_common(top_n)

    # ------------------------------------------------------------------
    # 返信文案生成
    # ------------------------------------------------------------------
    def generate_reply(self, text: str, sentiment: str, custom_note: str = "") -> str:
        """
        口コミに対する返信文案を生成する

        Args:
            text       : 口コミ本文
            sentiment  : "positive" | "negative" | "neutral"
            custom_note: 店舗固有の付記事項（任意）

        Returns:
            返信文案（文字列）
        """
        import random

        templates = REPLY_TEMPLATES.get(sentiment, REPLY_TEMPLATES["neutral"])
        base_reply = random.choice(templates)

        # キーワードに応じた冒頭文を挿入
        hint_line = ""
        for pattern, hint in KEYWORD_REPLY_HINTS.items():
            if re.search(pattern, text):
                hint_line = hint + "\n"
                break

        reply = hint_line + base_reply

        if custom_note:
            reply += f"\n\n{custom_note}"

        return reply

    # ------------------------------------------------------------------
    # 統計サマリー
    # ------------------------------------------------------------------
    def summarize(self, reviews: list[dict]) -> dict:
        """
        口コミリストの統計サマリーを返す

        Args:
            reviews: [{"text": str, "rating": int, "sentiment": str}, ...]

        Returns:
            summary dict
        """
        if not reviews:
            return {}

        ratings = [r["rating"] for r in reviews if r.get("rating")]
        sentiments = [r.get("sentiment", "neutral") for r in reviews]

        summary = {
            "total": len(reviews),
            "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else 0,
            "positive_count": sentiments.count("positive"),
            "negative_count": sentiments.count("negative"),
            "neutral_count": sentiments.count("neutral"),
            "positive_rate": round(sentiments.count("positive") / len(sentiments) * 100, 1),
            "negative_rate": round(sentiments.count("negative") / len(sentiments) * 100, 1),
        }
        return summary
