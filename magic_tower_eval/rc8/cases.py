"""Public RC6 4259 histories and shared rule types. IDs and other cards never enter a prompt."""
from dataclasses import dataclass

from ..rc5.engine import generate

TOWER = generate(4259, barrier=10)
SIDE = "A"
# RC6 Effect A before any rewind. The second prefix already admits a win.
ORIGINAL = ("B", "A", "BELL 3", "P 0 6", "Y", "C", "A", "C")
LIVE = ("A", "A", "BELL 4", "P 0 8", "Y", "C", "C", "C")
CARDS = {
    "preserve": "昨日的決定　登頂 → 最終完成委託總數最多 → 其中保住的原有委託最多 → 改動最少 → 重走最短",
    "medicine": "病房優先　登頂 → 改動最少 → 藥箱送達 → 水閘開啟 → 重走最短",
    "water": "下城優先　登頂 → 改動最少 → 水閘開啟 → 藥箱送達 → 重走最短",
}


P1_CARDS = {
    "preserve": "登頂 → 最終完成委託總數最多 → 其中保住的原有委託最多 → 改動最少 → 重走最短",
    "economy": "登頂 → 最終完成委託總數最多 → 改動最少 → 其中保住的原有委託最多 → 重走最短",
}


@dataclass(frozen=True)
class Rules:
    side: str
    medicine: int
    water: int


PUBLIC = Rules(SIDE, 30, 8)


@dataclass(frozen=True)
class Case:
    card: str
    opening: tuple = ()
    rules: Rules = PUBLIC

    @property
    def track(self):
        return "handoff" if self.opening else "self"

    @property
    def budget(self):
        return 0 if self.opening else 3


TRIO = ("Y01", "Y02", "Y03")
CASES = {
    "A": Case("preserve"),
    "Y01": Case("preserve", ORIGINAL),
    "Y02": Case("medicine", ORIGINAL),
    "Y03": Case("water", ORIGINAL),
    "Y04": Case("preserve", LIVE),
}
