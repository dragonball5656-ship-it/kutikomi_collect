"""
口コミ分析ツール GUIアプリケーション本体
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import threading
import os

from analyzer import ReviewAnalyzer
from data_manager import DataManager
from chart_viewer import ChartViewer
from places_scraper import PlacesScraper


# カラーテーマ
COLORS = {
    "bg": "#F5F5F5",
    "sidebar": "#2C3E50",
    "sidebar_text": "#ECF0F1",
    "sidebar_active": "#3498DB",
    "header": "#2980B9",
    "header_text": "#FFFFFF",
    "positive": "#27AE60",
    "negative": "#E74C3C",
    "neutral": "#95A5A6",
    "card": "#FFFFFF",
    "border": "#BDC3C7",
    "accent": "#3498DB",
    "text": "#2C3E50",
    "subtext": "#7F8C8D",
}

SENTIMENT_LABELS = {
    "positive": "😊 ポジティブ",
    "negative": "😞 ネガティブ",
    "neutral":  "😐 ニュートラル",
}


class ReviewAnalyzerApp:
    """メインアプリケーションクラス"""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("🏪 店舗向け口コミ分析ツール")
        self.root.geometry("1100x720")
        self.root.minsize(900, 600)
        self.root.configure(bg=COLORS["bg"])

        self.analyzer = ReviewAnalyzer()
        self.data_mgr = DataManager()
        self.chart_viewer = ChartViewer()
        self._scraper: PlacesScraper | None = None

        self._selected_review_id: int | None = None
        self._found_places: list[dict] = []  # 検索結果キャッシュ

        self._build_ui()
        self._load_sample_data()

    # ==================================================================
    # UI 構築
    # ==================================================================
    def _build_ui(self):
        """メインレイアウトを構築する"""
        # ── ヘッダー ──────────────────────────────────────────────────
        header = tk.Frame(self.root, bg=COLORS["header"], height=50)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header,
            text="🏪  店舗向け口コミ分析ツール",
            font=("Yu Gothic UI", 14, "bold"),
            bg=COLORS["header"],
            fg=COLORS["header_text"],
        ).pack(side="left", padx=16, pady=10)

        # ── メインフレーム ───────────────────────────────────────────
        main_frame = tk.Frame(self.root, bg=COLORS["bg"])
        main_frame.pack(fill="both", expand=True)

        # ── サイドバー ───────────────────────────────────────────────
        sidebar = tk.Frame(main_frame, bg=COLORS["sidebar"], width=170)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        self._nav_buttons: dict[str, tk.Button] = {}
        nav_items = [
            ("📋 口コミ一覧",  "list",    self._show_list_tab),
            ("➕ 口コミ追加",  "add",     self._show_add_tab),
            ("🗺 口コミ収集",  "collect", self._show_collect_tab),
            ("📊 グラフ分析",  "chart",   self._show_chart_tab),
            ("🔑 キーワード",  "keyword", self._show_keyword_tab),
            ("💾 エクスポート","export",  self._show_export_tab),
        ]
        tk.Label(
            sidebar, text="メニュー",
            font=("Yu Gothic UI", 9),
            bg=COLORS["sidebar"],
            fg="#95A5A6",
        ).pack(pady=(16, 4))

        for label, key, cmd in nav_items:
            btn = tk.Button(
                sidebar,
                text=label,
                font=("Yu Gothic UI", 10),
                bg=COLORS["sidebar"],
                fg=COLORS["sidebar_text"],
                activebackground=COLORS["sidebar_active"],
                activeforeground="white",
                relief="flat",
                anchor="w",
                padx=16,
                pady=8,
                cursor="hand2",
                command=cmd,
            )
            btn.pack(fill="x")
            self._nav_buttons[key] = btn

        # ── コンテンツエリア ─────────────────────────────────────────
        self.content = tk.Frame(main_frame, bg=COLORS["bg"])
        self.content.pack(side="left", fill="both", expand=True)

        # 各タブフレームを作成（最初は非表示）
        self._frames: dict[str, tk.Frame] = {}
        for key in ("list", "add", "collect", "chart", "keyword", "export"):
            frame = tk.Frame(self.content, bg=COLORS["bg"])
            self._frames[key] = frame

        self._build_list_tab()
        self._build_add_tab()
        self._build_collect_tab()
        self._build_chart_tab()
        self._build_keyword_tab()
        self._build_export_tab()

        # 初期表示
        self._show_list_tab()

    # ------------------------------------------------------------------
    # タブ切替
    # ------------------------------------------------------------------
    def _switch_tab(self, active_key: str):
        for key, frame in self._frames.items():
            frame.pack_forget()
        self._frames[active_key].pack(fill="both", expand=True, padx=16, pady=12)

        for key, btn in self._nav_buttons.items():
            btn.config(
                bg=COLORS["sidebar_active"] if key == active_key else COLORS["sidebar"]
            )

    def _show_list_tab(self):
        self._switch_tab("list")
        self._refresh_list()

    def _show_add_tab(self):
        self._switch_tab("add")

    def _show_chart_tab(self):
        self._switch_tab("chart")
        self._refresh_chart()

    def _show_keyword_tab(self):
        self._switch_tab("keyword")
        self._refresh_keywords()

    def _show_export_tab(self):
        self._switch_tab("export")
        self._refresh_summary()

    def _show_collect_tab(self):
        self._switch_tab("collect")

    # ==================================================================
    # 📋 口コミ一覧タブ
    # ==================================================================
    def _build_list_tab(self):
        frame = self._frames["list"]

        # タイトル行
        title_row = tk.Frame(frame, bg=COLORS["bg"])
        title_row.pack(fill="x", pady=(0, 8))
        tk.Label(
            title_row, text="📋 口コミ一覧",
            font=("Yu Gothic UI", 13, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        ).pack(side="left")

        btn_row = tk.Frame(title_row, bg=COLORS["bg"])
        btn_row.pack(side="right")
        self._make_button(btn_row, "📂 CSV読み込み", self._import_csv).pack(side="left", padx=4)
        self._make_button(btn_row, "🗑 削除", self._delete_selected, danger=True).pack(side="left", padx=4)

        # フィルター行
        filter_row = tk.Frame(frame, bg=COLORS["bg"])
        filter_row.pack(fill="x", pady=(0, 6))

        tk.Label(filter_row, text="感情:", bg=COLORS["bg"], fg=COLORS["subtext"],
                 font=("Yu Gothic UI", 9)).pack(side="left")
        self._filter_sentiment = ttk.Combobox(
            filter_row, values=["すべて", "😊 ポジティブ", "😞 ネガティブ", "😐 ニュートラル"],
            state="readonly", width=14, font=("Yu Gothic UI", 9),
        )
        self._filter_sentiment.set("すべて")
        self._filter_sentiment.pack(side="left", padx=(4, 12))
        self._filter_sentiment.bind("<<ComboboxSelected>>", lambda _: self._refresh_list())

        tk.Label(filter_row, text="評価:", bg=COLORS["bg"], fg=COLORS["subtext"],
                 font=("Yu Gothic UI", 9)).pack(side="left")
        self._filter_rating = ttk.Combobox(
            filter_row, values=["すべて", "★5", "★4", "★3", "★2", "★1"],
            state="readonly", width=8, font=("Yu Gothic UI", 9),
        )
        self._filter_rating.set("すべて")
        self._filter_rating.pack(side="left", padx=(4, 12))
        self._filter_rating.bind("<<ComboboxSelected>>", lambda _: self._refresh_list())

        # Treeview
        cols = ("date", "reviewer", "rating", "sentiment", "text", "replied")
        col_conf = {
            "date":      ("日時",     100),
            "reviewer":  ("投稿者",    80),
            "rating":    ("評価",      60),
            "sentiment": ("感情",      90),
            "text":      ("口コミ",   340),
            "replied":   ("返信",      50),
        }
        tree_frame = tk.Frame(frame, bg=COLORS["bg"])
        tree_frame.pack(fill="both", expand=True)

        style = ttk.Style()
        style.configure("Custom.Treeview", rowheight=26, font=("Yu Gothic UI", 9))
        style.configure("Custom.Treeview.Heading", font=("Yu Gothic UI", 9, "bold"))

        self.tree = ttk.Treeview(
            tree_frame, columns=cols, show="headings",
            style="Custom.Treeview", selectmode="browse",
        )
        for col in cols:
            label, width = col_conf[col]
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, minwidth=40)

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.tag_configure("positive", foreground=COLORS["positive"])
        self.tree.tag_configure("negative", foreground=COLORS["negative"])
        self.tree.tag_configure("neutral",  foreground=COLORS["neutral"])

        self.tree.bind("<<TreeviewSelect>>", self._on_review_select)

        # ── 詳細・返信パネル ─────────────────────────────────────────
        detail_frame = tk.LabelFrame(
            frame, text="選択中の口コミ詳細 / 返信文案",
            font=("Yu Gothic UI", 9, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        )
        detail_frame.pack(fill="x", pady=(8, 0))

        # 左：口コミ本文
        left = tk.Frame(detail_frame, bg=COLORS["bg"])
        left.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        tk.Label(left, text="口コミ本文", font=("Yu Gothic UI", 9, "bold"),
                 bg=COLORS["bg"], fg=COLORS["subtext"]).pack(anchor="w")
        self._detail_text = scrolledtext.ScrolledText(
            left, height=4, font=("Yu Gothic UI", 10),
            wrap="word", state="disabled", bg="#FAFAFA",
        )
        self._detail_text.pack(fill="both", expand=True)

        # 右：返信文案
        right = tk.Frame(detail_frame, bg=COLORS["bg"])
        right.pack(side="left", fill="both", expand=True, padx=6, pady=4)

        reply_header = tk.Frame(right, bg=COLORS["bg"])
        reply_header.pack(fill="x")
        tk.Label(reply_header, text="返信文案", font=("Yu Gothic UI", 9, "bold"),
                 bg=COLORS["bg"], fg=COLORS["subtext"]).pack(side="left")
        self._make_button(reply_header, "✨ 文案生成", self._generate_reply,
                          small=True).pack(side="left", padx=4)
        self._make_button(reply_header, "📋 コピー", self._copy_reply,
                          small=True).pack(side="left", padx=2)

        self._reply_text = scrolledtext.ScrolledText(
            right, height=4, font=("Yu Gothic UI", 10), wrap="word", bg="#FAFAFA",
        )
        self._reply_text.pack(fill="both", expand=True)

        save_btn_row = tk.Frame(right, bg=COLORS["bg"])
        save_btn_row.pack(fill="x", pady=(2, 0))
        self._make_button(save_btn_row, "💾 返信を保存", self._save_reply).pack(side="right")

    def _refresh_list(self):
        """ツリービューを更新する"""
        self.tree.delete(*self.tree.get_children())

        sentiment_filter = self._filter_sentiment.get()
        rating_filter = self._filter_rating.get()

        sentiment_map = {
            "😊 ポジティブ": "positive",
            "😞 ネガティブ": "negative",
            "😐 ニュートラル": "neutral",
        }

        for r in self.data_mgr.reviews:
            # フィルタリング
            if sentiment_filter != "すべて":
                if r["sentiment"] != sentiment_map.get(sentiment_filter):
                    continue
            if rating_filter != "すべて":
                target_rating = int(rating_filter.replace("★", ""))
                if r["rating"] != target_rating:
                    continue

            short_text = r["text"][:50] + "…" if len(r["text"]) > 50 else r["text"]
            self.tree.insert(
                "", "end",
                iid=str(r["id"]),
                values=(
                    r["date"],
                    r["reviewer"],
                    "★" * r["rating"] + "☆" * (5 - r["rating"]),
                    SENTIMENT_LABELS.get(r["sentiment"], r["sentiment"]),
                    short_text,
                    "✓" if r.get("reply") else "",
                ),
                tags=(r["sentiment"],),
            )

    def _on_review_select(self, event):
        """ツリービューで行を選択したときの処理"""
        selected = self.tree.selection()
        if not selected:
            return
        review_id = int(selected[0])
        self._selected_review_id = review_id
        review = self.data_mgr.get_review(review_id)
        if not review:
            return

        # 口コミ本文を表示
        self._detail_text.config(state="normal")
        self._detail_text.delete("1.0", "end")
        self._detail_text.insert("1.0", review["text"])
        self._detail_text.config(state="disabled")

        # 返信文案を表示（既存 or 空）
        self._reply_text.delete("1.0", "end")
        if review.get("reply"):
            self._reply_text.insert("1.0", review["reply"])

    def _generate_reply(self):
        """選択中の口コミの返信文案を生成する"""
        if self._selected_review_id is None:
            messagebox.showinfo("情報", "口コミを選択してください")
            return
        review = self.data_mgr.get_review(self._selected_review_id)
        if not review:
            return

        reply = self.analyzer.generate_reply(review["text"], review["sentiment"])
        self._reply_text.delete("1.0", "end")
        self._reply_text.insert("1.0", reply)

    def _copy_reply(self):
        """返信文案をクリップボードにコピーする"""
        text = self._reply_text.get("1.0", "end").strip()
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            messagebox.showinfo("コピー完了", "返信文案をクリップボードにコピーしました")

    def _save_reply(self):
        """返信文案を口コミデータに保存する"""
        if self._selected_review_id is None:
            messagebox.showinfo("情報", "口コミを選択してください")
            return
        reply = self._reply_text.get("1.0", "end").strip()
        self.data_mgr.update_reply(self._selected_review_id, reply)
        messagebox.showinfo("保存完了", "返信文案を保存しました")
        self._refresh_list()

    def _delete_selected(self):
        """選択中の口コミを削除する"""
        if self._selected_review_id is None:
            messagebox.showinfo("情報", "口コミを選択してください")
            return
        if messagebox.askyesno("確認", "選択中の口コミを削除しますか？"):
            self.data_mgr.delete_review(self._selected_review_id)
            self._selected_review_id = None
            self._refresh_list()

    def _import_csv(self):
        """CSVファイルから口コミを読み込む"""
        filepath = filedialog.askopenfilename(
            title="CSVファイルを選択",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if not filepath:
            return

        count, errors = self.data_mgr.load_csv(filepath)

        # 感情分析を実行
        for r in self.data_mgr.reviews:
            if r["sentiment"] == "neutral" and r["sentiment_score"] == 0.0:
                sentiment, score = self.analyzer.analyze_sentiment(r["text"])
                r["sentiment"] = sentiment
                r["sentiment_score"] = score

        msg = f"{count} 件の口コミを読み込みました。"
        if errors:
            msg += f"\n\n警告:\n" + "\n".join(errors[:5])
        messagebox.showinfo("読み込み完了", msg)
        self._refresh_list()

    # ==================================================================
    # ➕ 口コミ追加タブ
    # ==================================================================
    def _build_add_tab(self):
        frame = self._frames["add"]

        tk.Label(
            frame, text="➕ 口コミを追加",
            font=("Yu Gothic UI", 13, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        ).pack(anchor="w", pady=(0, 12))

        card = tk.Frame(frame, bg=COLORS["card"], relief="solid", bd=1)
        card.pack(fill="x", ipadx=16, ipady=12)

        def row(parent, label, widget_builder):
            f = tk.Frame(parent, bg=COLORS["card"])
            f.pack(fill="x", padx=16, pady=5)
            tk.Label(f, text=label, width=10, anchor="e",
                     font=("Yu Gothic UI", 10), bg=COLORS["card"],
                     fg=COLORS["subtext"]).pack(side="left", padx=(0, 8))
            w = widget_builder(f)
            w.pack(side="left", fill="x", expand=True)
            return w

        self._add_store = row(card, "店舗名",
                              lambda p: tk.Entry(p, font=("Yu Gothic UI", 10)))
        self._add_reviewer = row(card, "投稿者名",
                                 lambda p: tk.Entry(p, font=("Yu Gothic UI", 10)))

        # 評価スライダー
        rating_frame = tk.Frame(card, bg=COLORS["card"])
        rating_frame.pack(fill="x", padx=16, pady=5)
        tk.Label(rating_frame, text="評価", width=10, anchor="e",
                 font=("Yu Gothic UI", 10), bg=COLORS["card"],
                 fg=COLORS["subtext"]).pack(side="left", padx=(0, 8))
        self._add_rating_var = tk.IntVar(value=3)
        self._rating_label = tk.Label(rating_frame, text="★3",
                                      font=("Yu Gothic UI", 11, "bold"),
                                      bg=COLORS["card"], fg="#F39C12", width=4)
        self._rating_label.pack(side="left")

        def update_rating_label(val):
            v = int(float(val))
            self._rating_label.config(text="★" * v + "☆" * (5 - v))

        ttk.Scale(rating_frame, from_=1, to=5, variable=self._add_rating_var,
                  orient="horizontal", length=200,
                  command=update_rating_label).pack(side="left", padx=8)
        tk.Label(rating_frame, text="1〜5",
                 font=("Yu Gothic UI", 9), bg=COLORS["card"],
                 fg=COLORS["subtext"]).pack(side="left")

        # 口コミ本文
        text_frame = tk.Frame(card, bg=COLORS["card"])
        text_frame.pack(fill="x", padx=16, pady=5)
        tk.Label(text_frame, text="口コミ本文", width=10, anchor="ne",
                 font=("Yu Gothic UI", 10), bg=COLORS["card"],
                 fg=COLORS["subtext"]).pack(side="left", padx=(0, 8))
        self._add_text = scrolledtext.ScrolledText(
            text_frame, height=5, font=("Yu Gothic UI", 10), wrap="word",
        )
        self._add_text.pack(side="left", fill="x", expand=True)

        # タグ
        self._add_tags = row(card, "タグ",
                             lambda p: tk.Entry(p, font=("Yu Gothic UI", 10)))
        tk.Label(card, text="※ カンマ区切りで複数入力可",
                 font=("Yu Gothic UI", 8), bg=COLORS["card"],
                 fg=COLORS["subtext"]).pack(anchor="e", padx=16)

        # 送信ボタン
        btn_row = tk.Frame(card, bg=COLORS["card"])
        btn_row.pack(fill="x", padx=16, pady=(8, 4))
        self._make_button(btn_row, "✅ 口コミを登録して分析",
                          self._submit_review, large=True).pack(side="right")

        # 結果プレビュー
        self._add_result_frame = tk.LabelFrame(
            frame, text="分析結果プレビュー",
            font=("Yu Gothic UI", 9, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        )
        self._add_result_frame.pack(fill="x", pady=(12, 0))
        self._add_result_label = tk.Label(
            self._add_result_frame, text="口コミを登録すると感情分析結果がここに表示されます",
            font=("Yu Gothic UI", 10), bg=COLORS["bg"], fg=COLORS["subtext"],
        )
        self._add_result_label.pack(pady=8)

    def _submit_review(self):
        """フォームの内容を口コミとして登録し感情分析を実行する"""
        text = self._add_text.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning("入力エラー", "口コミ本文を入力してください")
            return

        rating = self._add_rating_var.get()
        store = self._add_store.get().strip()
        reviewer = self._add_reviewer.get().strip() or "匿名"
        tags = self._add_tags.get().strip()

        sentiment, score = self.analyzer.analyze_sentiment(text)
        reply = self.analyzer.generate_reply(text, sentiment)

        review = self.data_mgr.add_review(
            text=text,
            rating=rating,
            store_name=store,
            reviewer=reviewer,
            sentiment=sentiment,
            sentiment_score=score,
            reply=reply,
            tags=tags,
        )

        # 結果プレビュー
        label_text = (
            f"感情: {SENTIMENT_LABELS.get(sentiment)}  |  "
            f"スコア: {score:+.3f}  |  "
            f"返信文案も自動生成しました ✓"
        )
        color = COLORS.get(sentiment, COLORS["text"])
        self._add_result_label.config(text=label_text, fg=color)

        # フォームリセット
        self._add_text.delete("1.0", "end")
        self._add_store.delete(0, "end")
        self._add_reviewer.delete(0, "end")
        self._add_tags.delete(0, "end")
        self._add_rating_var.set(3)
        self._rating_label.config(text="★3")

        messagebox.showinfo("登録完了",
                            f"口コミを登録しました\n感情: {SENTIMENT_LABELS.get(sentiment)}")

    # ==================================================================
    # 📊 グラフ分析タブ
    # ==================================================================
    def _build_chart_tab(self):
        frame = self._frames["chart"]

        title_row = tk.Frame(frame, bg=COLORS["bg"])
        title_row.pack(fill="x", pady=(0, 8))
        tk.Label(
            title_row, text="📊 グラフ分析",
            font=("Yu Gothic UI", 13, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        ).pack(side="left")
        self._make_button(title_row, "🔄 更新", self._refresh_chart).pack(side="right")

        # グラフ選択
        sel_frame = tk.Frame(frame, bg=COLORS["bg"])
        sel_frame.pack(fill="x", pady=(0, 6))
        tk.Label(sel_frame, text="表示するグラフ:",
                 font=("Yu Gothic UI", 10), bg=COLORS["bg"],
                 fg=COLORS["subtext"]).pack(side="left")

        self._chart_type = ttk.Combobox(
            sel_frame,
            values=["評価分布（棒グラフ）", "感情比率（円グラフ）", "評価推移（折れ線）"],
            state="readonly", width=22, font=("Yu Gothic UI", 10),
        )
        self._chart_type.set("評価分布（棒グラフ）")
        self._chart_type.pack(side="left", padx=8)
        self._make_button(sel_frame, "表示", self._refresh_chart).pack(side="left")

        self._chart_canvas_frame = tk.Frame(frame, bg=COLORS["card"],
                                            relief="solid", bd=1)
        self._chart_canvas_frame.pack(fill="both", expand=True)

    def _refresh_chart(self):
        """グラフを再描画する"""
        for w in self._chart_canvas_frame.winfo_children():
            w.destroy()

        if not self.data_mgr.reviews:
            tk.Label(
                self._chart_canvas_frame,
                text="口コミデータがありません",
                font=("Yu Gothic UI", 12),
                bg=COLORS["card"], fg=COLORS["subtext"],
            ).pack(expand=True)
            return

        chart_type = self._chart_type.get()
        try:
            if chart_type == "評価分布（棒グラフ）":
                widget = self.chart_viewer.rating_bar_chart(
                    self._chart_canvas_frame, self.data_mgr.reviews
                )
            elif chart_type == "感情比率（円グラフ）":
                widget = self.chart_viewer.sentiment_pie_chart(
                    self._chart_canvas_frame, self.data_mgr.reviews
                )
            else:
                widget = self.chart_viewer.rating_trend_chart(
                    self._chart_canvas_frame, self.data_mgr.reviews
                )
            widget.pack(fill="both", expand=True)
        except Exception as e:
            tk.Label(
                self._chart_canvas_frame,
                text=f"グラフ表示エラー: {e}",
                font=("Yu Gothic UI", 11),
                bg=COLORS["card"], fg=COLORS["negative"],
            ).pack(expand=True)

    # ==================================================================
    # 🔑 キーワードタブ
    # ==================================================================
    def _build_keyword_tab(self):
        frame = self._frames["keyword"]

        title_row = tk.Frame(frame, bg=COLORS["bg"])
        title_row.pack(fill="x", pady=(0, 8))
        tk.Label(
            title_row, text="🔑 頻出キーワード分析",
            font=("Yu Gothic UI", 13, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        ).pack(side="left")
        self._make_button(title_row, "🔄 更新", self._refresh_keywords).pack(side="right")

        # フィルター
        flt = tk.Frame(frame, bg=COLORS["bg"])
        flt.pack(fill="x", pady=(0, 6))
        tk.Label(flt, text="対象:",
                 font=("Yu Gothic UI", 10), bg=COLORS["bg"],
                 fg=COLORS["subtext"]).pack(side="left")
        self._kw_filter = ttk.Combobox(
            flt, values=["すべて", "😊 ポジティブのみ", "😞 ネガティブのみ"],
            state="readonly", width=18, font=("Yu Gothic UI", 10),
        )
        self._kw_filter.set("すべて")
        self._kw_filter.pack(side="left", padx=8)
        self._make_button(flt, "分析", self._refresh_keywords).pack(side="left")

        # キーワードリスト
        kw_frame = tk.Frame(frame, bg=COLORS["bg"])
        kw_frame.pack(fill="both", expand=True)

        cols = ("rank", "keyword", "count", "bar")
        style = ttk.Style()
        style.configure("KW.Treeview", rowheight=28, font=("Yu Gothic UI", 11))
        style.configure("KW.Treeview.Heading", font=("Yu Gothic UI", 10, "bold"))

        self.kw_tree = ttk.Treeview(
            kw_frame, columns=cols, show="headings", style="KW.Treeview",
        )
        self.kw_tree.heading("rank",    text="順位")
        self.kw_tree.heading("keyword", text="キーワード")
        self.kw_tree.heading("count",   text="出現回数")
        self.kw_tree.heading("bar",     text="割合")
        self.kw_tree.column("rank",    width=60,  anchor="center")
        self.kw_tree.column("keyword", width=200)
        self.kw_tree.column("count",   width=90,  anchor="center")
        self.kw_tree.column("bar",     width=300)

        vsb = ttk.Scrollbar(kw_frame, orient="vertical", command=self.kw_tree.yview)
        self.kw_tree.configure(yscrollcommand=vsb.set)
        self.kw_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _refresh_keywords(self):
        """キーワードリストを更新する"""
        self.kw_tree.delete(*self.kw_tree.get_children())
        if not self.data_mgr.reviews:
            return

        sentiment_map = {
            "😊 ポジティブのみ": "positive",
            "😞 ネガティブのみ": "negative",
        }
        flt = self._kw_filter.get()
        target = sentiment_map.get(flt)

        texts = [
            r["text"] for r in self.data_mgr.reviews
            if target is None or r["sentiment"] == target
        ]

        keywords = self.analyzer.extract_keywords(texts, top_n=20)
        if not keywords:
            return

        max_count = keywords[0][1]
        for i, (word, count) in enumerate(keywords, 1):
            bar_len = int(count / max_count * 30)
            bar = "█" * bar_len
            self.kw_tree.insert("", "end", values=(f"{i}", word, f"{count} 回", bar))

    # ==================================================================
    # 🗺 口コミ収集タブ（Google Places API）
    # ==================================================================
    def _build_collect_tab(self):
        frame = self._frames["collect"]

        tk.Label(
            frame, text="🗺 Google マップから口コミを収集",
            font=("Yu Gothic UI", 13, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        ).pack(anchor="w", pady=(0, 10))

        # ── API キー設定 ─────────────────────────────────────────────
        key_card = tk.LabelFrame(
            frame, text="① API キー設定",
            font=("Yu Gothic UI", 9, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        )
        key_card.pack(fill="x", pady=(0, 8))

        key_row = tk.Frame(key_card, bg=COLORS["bg"])
        key_row.pack(fill="x", padx=12, pady=8)
        tk.Label(key_row, text="API キー:",
                 font=("Yu Gothic UI", 10), bg=COLORS["bg"],
                 fg=COLORS["subtext"]).pack(side="left")

        self._api_key_var = tk.StringVar()
        # 環境変数 GOOGLE_PLACES_API_KEY があれば自動セット
        self._api_key_var.set(os.environ.get("GOOGLE_PLACES_API_KEY", ""))

        api_entry = tk.Entry(
            key_row, textvariable=self._api_key_var,
            font=("Yu Gothic UI", 10), width=46, show="*",
        )
        api_entry.pack(side="left", padx=8)

        # 表示/非表示トグル
        self._show_key = False
        def toggle_key():
            self._show_key = not self._show_key
            api_entry.config(show="" if self._show_key else "*")
        tk.Button(
            key_row, text="👁", font=("Yu Gothic UI", 9),
            bg=COLORS["bg"], relief="flat", cursor="hand2",
            command=toggle_key,
        ).pack(side="left")

        self._make_button(key_row, "✅ 確認", self._validate_api_key,
                          small=True).pack(side="left", padx=6)

        self._key_status_label = tk.Label(
            key_card, text="", font=("Yu Gothic UI", 9),
            bg=COLORS["bg"], fg=COLORS["subtext"],
        )
        self._key_status_label.pack(anchor="w", padx=12, pady=(0, 6))

        # ── 店舗検索 ─────────────────────────────────────────────────
        search_card = tk.LabelFrame(
            frame, text="② 店舗を検索",
            font=("Yu Gothic UI", 9, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        )
        search_card.pack(fill="x", pady=(0, 8))

        search_row = tk.Frame(search_card, bg=COLORS["bg"])
        search_row.pack(fill="x", padx=12, pady=8)
        tk.Label(search_row, text="店舗名・住所:",
                 font=("Yu Gothic UI", 10), bg=COLORS["bg"],
                 fg=COLORS["subtext"]).pack(side="left")
        self._search_query = tk.Entry(
            search_row, font=("Yu Gothic UI", 10), width=36,
        )
        self._search_query.pack(side="left", padx=8)
        self._search_query.bind("<Return>", lambda _: self._search_places())
        self._make_button(search_row, "🔍 検索", self._search_places).pack(side="left")

        tk.Label(search_card,
                 text="例: 「銀座 寿司 東京」「スターバックス 渋谷」",
                 font=("Yu Gothic UI", 8), bg=COLORS["bg"],
                 fg=COLORS["subtext"]).pack(anchor="w", padx=12, pady=(0, 6))

        # 検索結果リスト
        result_frame = tk.Frame(search_card, bg=COLORS["bg"])
        result_frame.pack(fill="x", padx=12, pady=(0, 8))

        cols = ("name", "address", "rating", "total")
        style = ttk.Style()
        style.configure("PL.Treeview", rowheight=24, font=("Yu Gothic UI", 9))
        style.configure("PL.Treeview.Heading", font=("Yu Gothic UI", 9, "bold"))

        self._places_tree = ttk.Treeview(
            result_frame, columns=cols, show="headings",
            style="PL.Treeview", height=5, selectmode="browse",
        )
        self._places_tree.heading("name",    text="店舗名")
        self._places_tree.heading("address", text="住所")
        self._places_tree.heading("rating",  text="評価")
        self._places_tree.heading("total",   text="口コミ数")
        self._places_tree.column("name",    width=200)
        self._places_tree.column("address", width=340)
        self._places_tree.column("rating",  width=60, anchor="center")
        self._places_tree.column("total",   width=80, anchor="center")

        vsb2 = ttk.Scrollbar(result_frame, orient="vertical",
                              command=self._places_tree.yview)
        self._places_tree.configure(yscrollcommand=vsb2.set)
        self._places_tree.pack(side="left", fill="x", expand=True)
        vsb2.pack(side="right", fill="y")

        # ── 口コミ取得 ───────────────────────────────────────────────
        fetch_card = tk.LabelFrame(
            frame, text="③ 口コミを取得してインポート",
            font=("Yu Gothic UI", 9, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        )
        fetch_card.pack(fill="x", pady=(0, 8))

        fetch_row = tk.Frame(fetch_card, bg=COLORS["bg"])
        fetch_row.pack(fill="x", padx=12, pady=8)

        tk.Label(fetch_row, text="並び順:",
                 font=("Yu Gothic UI", 10), bg=COLORS["bg"],
                 fg=COLORS["subtext"]).pack(side="left")
        self._sort_order = ttk.Combobox(
            fetch_row,
            values=["newest（新着順）", "most_relevant（関連度順）"],
            state="readonly", width=22, font=("Yu Gothic UI", 9),
        )
        self._sort_order.set("newest（新着順）")
        self._sort_order.pack(side="left", padx=8)

        self._make_button(
            fetch_row, "📥 選択した店舗の口コミを取得",
            self._fetch_reviews, large=True,
        ).pack(side="left", padx=12)

        # 進捗・ステータス
        self._collect_status = tk.Label(
            fetch_card, text="店舗を選択して「口コミを取得」を押してください（API仕様で最大5件）",
            font=("Yu Gothic UI", 9), bg=COLORS["bg"], fg=COLORS["subtext"],
        )
        self._collect_status.pack(anchor="w", padx=12, pady=(0, 6))

        self._collect_progress = ttk.Progressbar(
            fetch_card, mode="indeterminate", length=400,
        )
        self._collect_progress.pack(anchor="w", padx=12, pady=(0, 8))

    # ------------------------------------------------------------------
    # 収集タブ処理
    # ------------------------------------------------------------------
    def _validate_api_key(self):
        """APIキーの有効性を確認する"""
        key = self._api_key_var.get().strip()
        if not key:
            self._key_status_label.config(
                text="⚠ APIキーを入力してください", fg=COLORS["negative"])
            return

        self._key_status_label.config(text="確認中…", fg=COLORS["subtext"])
        self.root.update()

        scraper = PlacesScraper(key)
        valid, msg = scraper.validate_key()

        if valid:
            self._scraper = scraper
            self._key_status_label.config(
                text=f"✅ {msg}", fg=COLORS["positive"])
        else:
            self._scraper = None
            self._key_status_label.config(
                text=f"❌ {msg}", fg=COLORS["negative"])

    def _search_places(self):
        """店舗を検索して結果をツリーに表示する"""
        key = self._api_key_var.get().strip()
        if not key:
            messagebox.showwarning("APIキー未設定",
                                   "まず API キーを入力して「✅ 確認」を押してください")
            return

        query = self._search_query.get().strip()
        if not query:
            messagebox.showwarning("入力エラー", "店舗名・住所を入力してください")
            return

        if not self._scraper:
            self._scraper = PlacesScraper(key)

        self._collect_status.config(text="検索中…", fg=COLORS["subtext"])
        self.root.update()

        try:
            places = self._scraper.search_places(query)
        except ValueError as e:
            messagebox.showerror("APIエラー", str(e))
            self._collect_status.config(text="検索失敗", fg=COLORS["negative"])
            return
        except Exception as e:
            messagebox.showerror("エラー", f"検索中にエラーが発生しました:\n{e}")
            self._collect_status.config(text="検索失敗", fg=COLORS["negative"])
            return

        self._places_tree.delete(*self._places_tree.get_children())
        self._found_places = places

        if not places:
            self._collect_status.config(
                text="該当する店舗が見つかりませんでした", fg=COLORS["negative"])
            return

        for p in places:
            self._places_tree.insert("", "end", values=(
                p["name"],
                p["address"],
                f"⭐ {p['rating']}" if p["rating"] else "—",
                f"{p['total_ratings']:,} 件" if p["total_ratings"] else "—",
            ))

        self._collect_status.config(
            text=f"{len(places)} 件の店舗が見つかりました。取得したい店舗を選択してください",
            fg=COLORS["positive"],
        )

    def _fetch_reviews(self):
        """選択した店舗の口コミを取得してインポートする"""
        if not self._scraper:
            key = self._api_key_var.get().strip()
            if not key:
                messagebox.showwarning("APIキー未設定",
                                       "まず API キーを入力して「✅ 確認」を押してください")
                return
            self._scraper = PlacesScraper(key)

        selected = self._places_tree.selection()
        if not selected:
            messagebox.showinfo("未選択", "店舗をクリックして選択してください")
            return

        idx = self._places_tree.index(selected[0])
        if idx >= len(self._found_places):
            messagebox.showerror("エラー", "店舗データが見つかりません。再検索してください")
            return

        place = self._found_places[idx]
        sort_raw = self._sort_order.get()
        sort_by = "newest" if "newest" in sort_raw else "most_relevant"

        # バックグラウンドで取得
        self._collect_progress.start(10)
        self._collect_status.config(
            text=f"「{place['name']}」の口コミを取得中…",
            fg=COLORS["subtext"])
        self.root.update()

        def worker():
            try:
                result = self._scraper.get_reviews(
                    place["place_id"],
                    sort_by=sort_by,
                )
                self.root.after(0, lambda: self._on_fetch_done(result))
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.root.after(0, lambda: self._on_fetch_error(str(e) or repr(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_fetch_done(self, result: dict):
        """口コミ取得完了後の処理"""
        self._collect_progress.stop()
        reviews = result.get("reviews", [])

        if not reviews:
            self._collect_status.config(
                text="口コミが見つかりませんでした（テキストなし口コミは除外されます）",
                fg=COLORS["negative"],
            )
            return

        imported = 0
        for r in reviews:
            sentiment, score = self.analyzer.analyze_sentiment(r["text"])
            reply = self.analyzer.generate_reply(r["text"], sentiment)
            self.data_mgr.add_review(
                text=r["text"],
                rating=r["rating"],
                reviewer=r["author"],
                store_name=result["name"],
                date=r["time"],
                sentiment=sentiment,
                sentiment_score=score,
                reply=reply,
            )
            imported += 1

        self._collect_status.config(
            text=(
                f"✅ 「{result['name']}」から {imported} 件の口コミをインポートしました。"
                f"（Googleマップ総評価: ⭐{result['rating']} / {result['total_ratings']:,}件）"
            ),
            fg=COLORS["positive"],
        )
        messagebox.showinfo(
            "取得完了",
            f"「{result['name']}」\n{imported} 件の口コミをインポートしました\n\n"
            f"「📋 口コミ一覧」タブで確認できます",
        )

    def _on_fetch_error(self, error_msg: str):
        """口コミ取得エラー時の処理"""
        self._collect_progress.stop()
        self._collect_status.config(
            text=f"❌ 取得エラー: {error_msg}", fg=COLORS["negative"])
        messagebox.showerror("取得エラー", f"口コミの取得に失敗しました:\n{error_msg}")

    # ==================================================================
    # 💾 エクスポートタブ
    # ==================================================================
    def _build_export_tab(self):
        frame = self._frames["export"]

        tk.Label(
            frame, text="💾 エクスポート / レポート",
            font=("Yu Gothic UI", 13, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        ).pack(anchor="w", pady=(0, 12))

        # サマリーカード
        self._summary_frame = tk.LabelFrame(
            frame, text="サマリー",
            font=("Yu Gothic UI", 9, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        )
        self._summary_frame.pack(fill="x", pady=(0, 12))
        self._summary_labels: dict[str, tk.Label] = {}

        summary_items = [
            ("total",          "口コミ総数"),
            ("avg_rating",     "平均評価"),
            ("positive_count", "ポジティブ"),
            ("negative_count", "ネガティブ"),
            ("neutral_count",  "ニュートラル"),
        ]
        row_frame = tk.Frame(self._summary_frame, bg=COLORS["bg"])
        row_frame.pack(fill="x", padx=12, pady=8)

        for key, label in summary_items:
            card = tk.Frame(row_frame, bg=COLORS["card"], relief="solid", bd=1,
                            width=140, height=70)
            card.pack(side="left", padx=6, ipadx=8, ipady=4)
            card.pack_propagate(False)
            tk.Label(card, text=label, font=("Yu Gothic UI", 9),
                     bg=COLORS["card"], fg=COLORS["subtext"]).pack(pady=(6, 0))
            lbl = tk.Label(card, text="—", font=("Yu Gothic UI", 16, "bold"),
                           bg=COLORS["card"], fg=COLORS["text"])
            lbl.pack()
            self._summary_labels[key] = lbl

        # エクスポートボタン群
        btn_card = tk.LabelFrame(
            frame, text="ファイル出力",
            font=("Yu Gothic UI", 9, "bold"),
            bg=COLORS["bg"], fg=COLORS["text"],
        )
        btn_card.pack(fill="x")
        btn_inner = tk.Frame(btn_card, bg=COLORS["bg"])
        btn_inner.pack(padx=12, pady=10)

        self._make_button(
            btn_inner, "📊 口コミデータを CSV 保存",
            self._export_csv, large=True,
        ).pack(side="left", padx=6)
        self._make_button(
            btn_inner, "📄 分析レポートを TXT 保存",
            self._export_report, large=True,
        ).pack(side="left", padx=6)

    def _refresh_summary(self):
        """サマリーラベルを更新する"""
        summary = self.analyzer.summarize(self.data_mgr.reviews)
        if not summary:
            return
        self._summary_labels["total"].config(text=f"{summary['total']} 件")
        self._summary_labels["avg_rating"].config(
            text=f"{summary['avg_rating']} ⭐"
        )
        self._summary_labels["positive_count"].config(
            text=f"{summary['positive_count']} 件",
            fg=COLORS["positive"],
        )
        self._summary_labels["negative_count"].config(
            text=f"{summary['negative_count']} 件",
            fg=COLORS["negative"],
        )
        self._summary_labels["neutral_count"].config(
            text=f"{summary['neutral_count']} 件",
            fg=COLORS["neutral"],
        )

    def _export_csv(self):
        filepath = filedialog.asksaveasfilename(
            title="CSVファイルを保存",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if not filepath:
            return
        if self.data_mgr.save_csv(filepath):
            messagebox.showinfo("保存完了", f"CSVを保存しました:\n{filepath}")
        else:
            messagebox.showerror("エラー", "CSVの保存に失敗しました")

    def _export_report(self):
        filepath = filedialog.asksaveasfilename(
            title="レポートを保存",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
        )
        if not filepath:
            return
        summary = self.analyzer.summarize(self.data_mgr.reviews)
        summary["keywords"] = self.analyzer.extract_keywords(
            [r["text"] for r in self.data_mgr.reviews], top_n=10
        )
        if self.data_mgr.export_report(filepath, summary):
            messagebox.showinfo("保存完了", f"レポートを保存しました:\n{filepath}")
        else:
            messagebox.showerror("エラー", "レポートの保存に失敗しました")

    # ==================================================================
    # ユーティリティ
    # ==================================================================
    def _make_button(self, parent, text: str, command,
                     danger=False, small=False, large=False) -> tk.Button:
        bg = COLORS["negative"] if danger else COLORS["accent"]
        font_size = 8 if small else (11 if large else 9)
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=("Yu Gothic UI", font_size),
            bg=bg,
            fg="white",
            activebackground="#2980B9" if not danger else "#C0392B",
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            padx=10 if not small else 6,
            pady=4 if not small else 2,
        )

    def _load_sample_data(self):
        """起動時にサンプル口コミを読み込む"""
        samples = [
            ("料理がとても美味しく、スタッフの接客も丁寧で大満足でした。また来たいと思います！", 5, "田中 太郎"),
            ("店内が清潔で居心地よく、コスパも良くて何度もリピートしています。", 5, "山田 花子"),
            ("料理は普通でしたが、特に不満もありませんでした。", 3, "佐藤 次郎"),
            ("待ち時間が長くて、スタッフの態度も少し冷たく感じました。改善を期待します。", 2, "鈴木 三郎"),
            ("新鮮な食材を使っていてヘルシーで美味しかったです。価格もお手頃です。", 4, "高橋 四郎"),
            ("注文が間違っていて対応が遅かったです。残念でした。", 1, "伊藤 五郎"),
            ("おしゃれな雰囲気で友人との食事に最適でした。料理の見た目も素敵でした。", 4, "渡辺 六子"),
            ("ボリュームがあって食べ応えがありました。また来ます！", 4, "中村 七美"),
        ]
        for text, rating, reviewer in samples:
            sentiment, score = self.analyzer.analyze_sentiment(text)
            reply = self.analyzer.generate_reply(text, sentiment)
            self.data_mgr.add_review(
                text=text, rating=rating, reviewer=reviewer,
                store_name="サンプル店舗",
                sentiment=sentiment, sentiment_score=score, reply=reply,
            )
