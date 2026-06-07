"""
店舗向け口コミ分析ツール
メインエントリーポイント
"""

import tkinter as tk
from app import ReviewAnalyzerApp


def main():
    root = tk.Tk()
    app = ReviewAnalyzerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
