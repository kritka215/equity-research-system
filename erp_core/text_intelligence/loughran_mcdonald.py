"""Official Loughran-McDonald Master Dictionary loader and negation-aware scorer."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

import pandas as pd

NEGATION_WORDS = frozenset(
    {
        "NO",
        "NOT",
        "NONE",
        "NEITHER",
        "NEVER",
        "NOBODY",
        "NOTHING",
        "NOWHERE",
        "HARDLY",
        "SCARCELY",
        "BARELY",
        "WITHOUT",
        "CANNOT",
        "CANT",
        "DIDNT",
        "DOESNT",
        "DONT",
        "ISNT",
        "WASNT",
        "WERENT",
        "WONT",
        "WOULDNT",
        "COULDNT",
        "SHOULDNT",
        "NOR",
    }
)

_TOKEN_RE = re.compile(r"[A-Za-z]+")


@dataclass(frozen=True)
class LMSentimentScores:
    """Loughran-McDonald counts and normalized ratios for a text span."""

    word_count: int
    negative_count: int
    positive_count: int
    uncertainty_count: int
    litigious_count: int
    strong_modal_count: int
    weak_modal_count: int
    constraining_count: int
    net_tone: float
    uncertainty_ratio: float
    litigious_ratio: float
    modal_balance: float


class LoughranMcDonaldScorer:
    """Scores financial prose using the official Loughran-McDonald Master Dictionary CSV."""

    def __init__(
        self,
        dictionary_path: str | Path = "data/external/loughran_mcdonald/Loughran-McDonald_MasterDictionary_1993-2025.csv",
        negation_window: int = 3,
    ) -> None:
        self.dictionary_path = Path(dictionary_path)
        self.negation_window = negation_window
        if not self.dictionary_path.exists():
            raise FileNotFoundError(
                f"Official Loughran-McDonald dictionary CSV not found at {self.dictionary_path}"
            )
        self.categories = self._load_dictionary(self.dictionary_path)

    @staticmethod
    def _load_dictionary(path: Path) -> dict[str, set[str]]:
        cols = [
            "Word",
            "Negative",
            "Positive",
            "Uncertainty",
            "Litigious",
            "Strong_Modal",
            "Weak_Modal",
            "Constraining",
        ]
        df = pd.read_csv(path, usecols=cols)
        df["Word"] = df["Word"].astype(str).str.upper().str.strip()
        cats: dict[str, set[str]] = {}
        for col in cols[1:]:
            cats[col] = set(df.loc[df[col].fillna(0).astype(int) > 0, "Word"])
        return cats

    def score_text(self, text: str) -> LMSentimentScores:
        """Compute negation-aware Loughran-McDonald sentiment counts and ratios."""
        tokens = [t.upper() for t in _TOKEN_RE.findall(text or "")]
        wc = len(tokens)
        if wc == 0:
            return LMSentimentScores(0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0)

        neg_set = self.categories["Negative"]
        pos_set = self.categories["Positive"]
        unc_set = self.categories["Uncertainty"]
        lit_set = self.categories["Litigious"]
        sm_set = self.categories["Strong_Modal"]
        wm_set = self.categories["Weak_Modal"]
        con_set = self.categories["Constraining"]

        neg = pos = unc = lit = sm = wm = con = 0

        for idx, tok in enumerate(tokens):
            window_start = max(0, idx - self.negation_window)
            is_negated = any(tokens[j] in NEGATION_WORDS for j in range(window_start, idx))

            if tok in neg_set:
                neg += 1
            elif tok in pos_set:
                if is_negated:
                    neg += 1
                else:
                    pos += 1

            if tok in unc_set:
                unc += 1
            if tok in lit_set:
                lit += 1
            if tok in sm_set:
                sm += 1
            if tok in wm_set:
                wm += 1
            if tok in con_set:
                con += 1

        return LMSentimentScores(
            word_count=wc,
            negative_count=neg,
            positive_count=pos,
            uncertainty_count=unc,
            litigious_count=lit,
            strong_modal_count=sm,
            weak_modal_count=wm,
            constraining_count=con,
            net_tone=(pos - neg) / wc,
            uncertainty_ratio=unc / wc,
            litigious_ratio=lit / wc,
            modal_balance=(sm - wm) / wc,
        )
