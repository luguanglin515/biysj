"""基于 n-gram 的语言统计评分。

原理：自然英语的字母组合服从稳定的统计规律，随机字母串则不符合。
把候选明文拆成 n 元组，累加其对数概率，得分越高的候选越像真实英语。
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

_MODEL_PATH = Path(__file__).resolve().parent.parent / "data" / "ngram_model.json"

# 英文常见单词，用于辅助打分（n-gram 之外的一层保险）
COMMON_WORDS = {
    "THE", "AND", "THAT", "HAVE", "FOR", "NOT", "WITH", "YOU", "THIS", "BUT",
    "HIS", "FROM", "THEY", "SAY", "HER", "SHE", "WILL", "ONE", "ALL", "WOULD",
    "THERE", "THEIR", "WHAT", "OUT", "ABOUT", "WHO", "GET", "WHICH", "WHEN",
    "MAKE", "CAN", "LIKE", "TIME", "JUST", "HIM", "KNOW", "TAKE", "PEOPLE",
    "INTO", "YEAR", "YOUR", "GOOD", "SOME", "COULD", "THEM", "SEE", "OTHER",
    "THAN", "THEN", "NOW", "LOOK", "ONLY", "COME", "ITS", "OVER", "THINK",
    "ALSO", "BACK", "AFTER", "USE", "TWO", "HOW", "OUR", "WORK", "FIRST",
    "WELL", "WAY", "EVEN", "NEW", "WANT", "BECAUSE", "ANY", "THESE", "GIVE",
    "DAY", "MOST", "US", "WAS", "WERE", "BEEN", "HAS", "HAD", "ARE", "WILL",
    "MESSAGE", "WEATHER", "ATTACK", "ENEMY", "FORCE", "NORTH", "SOUTH", "EAST",
    "WEST", "SECRET", "CIPHER", "CODE", "KEY", "MACHINE", "ROTOR", "SIGNAL",
    "TODAY", "TOMORROW", "NIGHT", "MORNING", "REPORT", "ORDERS", "POSITION",
}


class NGramScorer:
    """n-gram 对数概率评分器（单例式加载，避免重复读盘）。"""

    _instance: "NGramScorer | None" = None

    def __init__(self, model_path: Path = _MODEL_PATH, n: int = 4):
        with open(model_path, "r", encoding="utf-8") as f:
            payload = json.load(f)

        self.n = n
        models = payload["models"]
        self.tables: Dict[int, Dict[str, float]] = {}
        self.unknown: Dict[int, float] = {}

        for key, data in models.items():
            k = int(key)
            total = data["total"]
            counts = data["counts"]
            log_total = math.log10(total)
            table = {g: math.log10(c) - log_total for g, c in counts.items()}
            self.tables[k] = table
            # 未出现过的 n 元组：按「只出现过百分之一」估计
            self.unknown[k] = math.log10(0.01) - log_total

    @classmethod
    def get(cls) -> "NGramScorer":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # ------------------------------------------------------------------
    def raw_score(self, text: str, n: int | None = None) -> float:
        """返回文本的 n-gram 总对数概率（已按长度归一化，越高越像英语）。"""
        n = n or self.n
        table = self.tables[n]
        floor = self.unknown[n]
        text = text.upper()
        if len(text) < n:
            return -99.0

        total = 0.0
        count = 0
        get = table.get
        for i in range(len(text) - n + 1):
            total += get(text[i : i + n], floor)
            count += 1
        return total / count if count else -99.0

    def word_score(self, text: str) -> float:
        """常见单词命中率，用于打破 n-gram 评分接近的僵局。"""
        if not text:
            return 0.0
        upper = text.upper()
        hits = 0
        for w in COMMON_WORDS:
            if len(w) >= 3:
                hits += upper.count(w)
        return hits / max(1, len(upper) / 4.0)

    def score(self, text: str, n: int | None = None) -> float:
        """综合评分 = 0.85 × n-gram + 0.15 × 常见词命中。"""
        if not text:
            return -99.0
        return 0.85 * self.raw_score(text, n) + 0.15 * self.word_score(text)

    def score_batch(self, texts: List[str], n: int | None = None) -> List[float]:
        return [self.score(t, n) for t in texts]

    # ------------------------------------------------------------------
    def index_of_coincidence(self, text: str) -> float:
        """重合指数 IC：英文约 0.066，随机字母约 0.038。

        可以作为独立的教学指标，展示「为什么恩尼格玛密文看起来是随机的」。
        """
        text = text.upper()
        n = len(text)
        if n < 2:
            return 0.0
        freq: Dict[str, int] = {}
        for ch in text:
            freq[ch] = freq.get(ch, 0) + 1
        total = sum(v * (v - 1) for v in freq.values())
        return total / (n * (n - 1))


_scorer = NGramScorer.get()


def score_text(text: str) -> float:
    return _scorer.score(text)


def coincidence(text: str) -> float:
    return _scorer.index_of_coincidence(text)
