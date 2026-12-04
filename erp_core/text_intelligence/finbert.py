"""FinBERT adapter with strict honesty when dependencies or weights are unavailable."""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class FinBertScore:
    """FinBERT probability output or explicit unavailable status."""

    positive: float
    negative: float
    neutral: float
    net_score: float
    status: str


class FinBertScorer:
    """Wrapper around ProsusAI/finbert; marks unavailable instead of fabricating scores."""

    def __init__(self, model_name: str = "ProsusAI/finbert", enabled: bool = True, max_tokens: int = 512) -> None:
        self.model_name = model_name
        self.enabled = enabled
        self.max_tokens = max_tokens
        self._pipeline = None
        self.status = "disabled" if not enabled else "uninitialized"
        if enabled:
            self._try_load()

    def _try_load(self) -> None:
        try:
            import torch  # noqa: F401
            from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
        except ImportError:
            self.status = "unavailable_dependency"
            self._pipeline = None
            return

        try:
            tokenizer = AutoTokenizer.from_pretrained(self.model_name, local_files_only=True)
            model = AutoModelForSequenceClassification.from_pretrained(self.model_name, local_files_only=True)
            self._pipeline = pipeline(
                "sentiment-analysis",
                model=model,
                tokenizer=tokenizer,
                truncation=True,
                max_length=self.max_tokens,
                top_k=None,
            )
            self.status = "available"
        except Exception:
            self.status = "unavailable_weights"
            self._pipeline = None

    @property
    def is_available(self) -> bool:
        return self._pipeline is not None and self.status == "available"

    def score_batch(self, texts: list[str]) -> list[FinBertScore]:
        """Score a batch of paragraphs, returning NaN + explicit status if unavailable."""
        if not self.is_available:
            nan = math.nan
            return [FinBertScore(nan, nan, nan, nan, self.status) for _ in texts]

        outputs = self._pipeline(texts)
        results: list[FinBertScore] = []
        for item in outputs:
            probs = {entry["label"].lower(): float(entry["score"]) for entry in item}
            pos = probs.get("positive", math.nan)
            neg = probs.get("negative", math.nan)
            neu = probs.get("neutral", math.nan)
            net = pos - neg if not (math.isnan(pos) or math.isnan(neg)) else math.nan
            results.append(FinBertScore(pos, neg, neu, net, "available"))
        return results
