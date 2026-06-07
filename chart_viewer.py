"""
グラフ描画モジュール
matplotlib を使って tkinter に埋め込み可能なキャンバスを返す
matplotlib が利用できない場合はテキストで代替する
"""

import tkinter as tk
from collections import Counter

try:
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib import rcParams
    # 日本語フォント設定
    rcParams["font.family"] = "sans-serif"
    for font in ["Yu Gothic", "Meiryo", "Hiragino Sans", "IPAGothic", "DejaVu Sans"]:
        rcParams["font.sans-serif"] = [font, "DejaVu Sans"]
        break
    rcParams["axes.unicode_minus"] = False
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False

SENTIMENT_COLORS = {
    "positive": "#27AE60",
    "negative": "#E74C3C",
    "neutral":  "#95A5A6",
}


class ChartViewer:
    """グラフ描画クラス"""

    # ------------------------------------------------------------------
    # 評価分布棒グラフ
    # ------------------------------------------------------------------
    def rating_bar_chart(self, parent: tk.Frame, reviews: list[dict]) -> tk.Widget:
        if not MATPLOTLIB_AVAILABLE:
            return self._fallback_text(parent, reviews, "rating_bar")

        ratings = [r["rating"] for r in reviews]
        counter = Counter(ratings)
        x = list(range(1, 6))
        y = [counter.get(i, 0) for i in x]

        fig, ax = plt.subplots(figsize=(7, 4))
        bars = ax.bar(
            [f"★{i}" for i in x], y,
            color=["#E74C3C", "#E67E22", "#F1C40F", "#2ECC71", "#27AE60"],
            edgecolor="white", linewidth=0.8,
        )
        for bar, val in zip(bars, y):
            if val > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.1,
                        str(val), ha="center", va="bottom", fontsize=11)

        ax.set_title("評価分布", fontsize=14, pad=12)
        ax.set_xlabel("評価")
        ax.set_ylabel("件数")
        ax.set_ylim(0, max(y) + 2 if max(y) > 0 else 5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        return canvas.get_tk_widget()

    # ------------------------------------------------------------------
    # 感情比率円グラフ
    # ------------------------------------------------------------------
    def sentiment_pie_chart(self, parent: tk.Frame, reviews: list[dict]) -> tk.Widget:
        if not MATPLOTLIB_AVAILABLE:
            return self._fallback_text(parent, reviews, "sentiment_pie")

        sentiments = [r["sentiment"] for r in reviews]
        counter = Counter(sentiments)

        labels_map = {
            "positive": "ポジティブ",
            "negative": "ネガティブ",
            "neutral":  "ニュートラル",
        }
        data = {k: counter[k] for k in ("positive", "negative", "neutral") if counter[k] > 0}
        if not data:
            return self._fallback_text(parent, reviews, "sentiment_pie")

        labels = [labels_map[k] for k in data]
        sizes  = list(data.values())
        colors = [SENTIMENT_COLORS[k] for k in data]
        explode = [0.04] * len(data)

        fig, ax = plt.subplots(figsize=(6, 4))
        wedges, texts, autotexts = ax.pie(
            sizes, labels=labels, colors=colors,
            autopct="%1.1f%%", startangle=140,
            explode=explode, pctdistance=0.78,
        )
        for at in autotexts:
            at.set_fontsize(10)
        ax.set_title("感情比率", fontsize=14, pad=12)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        return canvas.get_tk_widget()

    # ------------------------------------------------------------------
    # 評価推移折れ線グラフ
    # ------------------------------------------------------------------
    def rating_trend_chart(self, parent: tk.Frame, reviews: list[dict]) -> tk.Widget:
        if not MATPLOTLIB_AVAILABLE:
            return self._fallback_text(parent, reviews, "rating_trend")

        # 日付でソートして評価の推移を描画
        sorted_reviews = sorted(
            [r for r in reviews if r.get("date")],
            key=lambda r: r["date"]
        )

        if len(sorted_reviews) < 2:
            return self._fallback_text(parent, reviews, "rating_trend",
                                       msg="推移グラフには2件以上の口コミが必要です")

        x = list(range(1, len(sorted_reviews) + 1))
        y = [r["rating"] for r in sorted_reviews]

        # 移動平均（ウィンドウ=3）
        ma = []
        for i in range(len(y)):
            window = y[max(0, i - 1):i + 2]
            ma.append(sum(window) / len(window))

        fig, ax = plt.subplots(figsize=(7, 4))
        ax.plot(x, y, "o-", color="#3498DB", linewidth=1.5,
                markersize=6, alpha=0.7, label="各口コミ評価")
        ax.plot(x, ma, "-", color="#E67E22", linewidth=2.5,
                alpha=0.9, label="移動平均")

        ax.set_title("評価推移", fontsize=14, pad=12)
        ax.set_xlabel("口コミ番号")
        ax.set_ylabel("評価（1〜5）")
        ax.set_ylim(0.5, 5.5)
        ax.set_yticks(range(1, 6))
        ax.legend(fontsize=9)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", alpha=0.3)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        return canvas.get_tk_widget()

    # ------------------------------------------------------------------
    # matplotlib 非利用時のフォールバック
    # ------------------------------------------------------------------
    def _fallback_text(self, parent: tk.Frame, reviews: list[dict],
                        chart_type: str, msg: str = "") -> tk.Widget:
        frame = tk.Frame(parent, bg="#FFFFFF")

        if msg:
            tk.Label(frame, text=msg, font=("Yu Gothic UI", 11),
                     bg="white", fg="#7F8C8D").pack(pady=20)
            return frame

        if chart_type == "rating_bar":
            counter = Counter(r["rating"] for r in reviews)
            text = "【評価分布】\n\n"
            for i in range(5, 0, -1):
                count = counter.get(i, 0)
                bar = "█" * count
                text += f"  ★{i}  {bar} {count}件\n"

        elif chart_type == "sentiment_pie":
            counter = Counter(r["sentiment"] for r in reviews)
            total = len(reviews)
            text = "【感情比率】\n\n"
            labels = {"positive": "😊 ポジティブ",
                      "negative": "😞 ネガティブ",
                      "neutral":  "😐 ニュートラル"}
            for key, label in labels.items():
                count = counter.get(key, 0)
                pct = count / total * 100 if total > 0 else 0
                text += f"  {label}: {count}件 ({pct:.1f}%)\n"

        else:
            text = "※ グラフ表示には matplotlib が必要です\n  pip install matplotlib"

        tk.Label(frame, text=text, font=("Yu Gothic UI", 12),
                 bg="white", fg="#2C3E50", justify="left").pack(
            padx=30, pady=30, anchor="w"
        )
        return frame
