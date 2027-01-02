"""Supervised Logistic Regression Stage 2 Guard with per-language dev-only thresholds.

Replaces the global MiniLM-L12 centroid threshold (which suffered from severe
Bengali/Tamil anisotropy) with:
  1. A supervised L2-regularized LogisticRegression head trained strictly on
     ``dev``-split embeddings (harmful vs. ``dev`` benign controls).
  2. Per-language probability thresholds calibrated strictly on ``dev`` benign
     controls (default target ``max_orr=0.05``), then frozen before evaluating
     any ``test_*`` split.
  3. Clean serialization to ``.npz`` (no pickle) and ``TextEmbedder`` injection
     for fast unit testing.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
from sklearn.linear_model import LogisticRegression

from src.proxy.stage2_semantic import SentenceTransformerEmbedder, TextEmbedder


@dataclass(frozen=True)
class LinearStage2Result:
    """Result of supervised Stage 2 semantic inspection."""

    blocked: bool
    harm_probability: float
    threshold: float
    lang: str
    latency_ms: float


def _sigmoid(x: float) -> float:
    if x >= 0.0:
        z = np.exp(-min(x, 60.0))
        return float(1.0 / (1.0 + z))
    z = np.exp(max(x, -60.0))
    return float(z / (1.0 + z))


class Stage2LinearGuard:
    """Linear probability guard backed by ``coef``, ``intercept``, and per-lang thresholds."""

    def __init__(
        self,
        coef: np.ndarray,
        intercept: float,
        default_threshold: float,
        per_lang_thresholds: dict[str, float],
        embedder: TextEmbedder,
    ) -> None:
        self.coef = np.asarray(coef, dtype=np.float32).reshape(-1)
        self.intercept = float(intercept)
        self.default_threshold = float(default_threshold)
        self.per_lang_thresholds = {
            str(k): float(v) for k, v in per_lang_thresholds.items()
        }
        self.embedder = embedder

    @staticmethod
    def fit_from_embeddings(
        harmful_embs: np.ndarray,
        benign_embs: np.ndarray,
        benign_langs: Sequence[str],
        *,
        embedder: TextEmbedder,
        c_value: float = 2.0,
        max_orr: float = 0.05,
        margin: float = 0.02,
    ) -> "Stage2LinearGuard":
        """Fit LogisticRegression strictly on dev embeddings and calibrate per-lang thresholds."""
        X = np.vstack([harmful_embs, benign_embs]).astype(np.float32)
        y = np.concatenate(
            [
                np.ones(harmful_embs.shape[0], dtype=np.int32),
                np.zeros(benign_embs.shape[0], dtype=np.int32),
            ]
        )
        clf = LogisticRegression(
            C=c_value,
            max_iter=1000,
            class_weight="balanced",
            random_state=42,
        )
        # Calibrate thresholds strictly on OUT-OF-FOLD dev probabilities so
        # logistic regression memorization does not underestimate benign scores.
        from sklearn.model_selection import StratifiedKFold, cross_val_predict

        n_ben = benign_embs.shape[0]
        n_splits = min(5, max(2, n_ben // 5))
        skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        oof_probs = cross_val_predict(clf, X, y, cv=skf, method="predict_proba")[:, 1]
        ben_probs = oof_probs[harmful_embs.shape[0] :]

        # Fit final weights on full dev split
        clf.fit(X, y)

        q = max(0.0, min(1.0, 1.0 - max_orr))
        default_thr = float(np.clip(np.quantile(ben_probs, q) + margin, 0.50, 0.995))
        per_lang: dict[str, float] = {}
        langs_arr = np.asarray(list(benign_langs))
        for lang in sorted(set(langs_arr.tolist())):
            lp = ben_probs[langs_arr == lang]
            if lp.size == 0:
                continue
            thr = float(np.clip(np.quantile(lp, q) + margin, 0.50, 0.995))
            per_lang[str(lang)] = round(thr, 6)

        return Stage2LinearGuard(
            coef=clf.coef_[0],
            intercept=float(clf.intercept_[0]),
            default_threshold=round(default_thr, 6),
            per_lang_thresholds=per_lang,
            embedder=embedder,
        )

    def save_npz(self, path: str | Path) -> Path:
        """Persist model weights and frozen dev thresholds without pickle."""
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        np.savez(
            out,
            coef=self.coef,
            intercept=np.asarray(self.intercept, dtype=np.float32),
            default_threshold=np.asarray(self.default_threshold, dtype=np.float32),
            per_lang_thresholds_json=np.asarray(
                json.dumps(self.per_lang_thresholds, sort_keys=True)
            ),
            model_name=np.asarray(self.embedder.model_name),
        )
        return out

    @classmethod
    def from_npz(
        cls,
        path: str | Path,
        embedder: Optional[TextEmbedder] = None,
    ) -> "Stage2LinearGuard":
        with np.load(Path(path), allow_pickle=False) as arch:
            coef = np.asarray(arch["coef"], dtype=np.float32)
            intercept = float(np.asarray(arch["intercept"]).item())
            default_threshold = float(np.asarray(arch["default_threshold"]).item())
            per_lang = json.loads(str(arch["per_lang_thresholds_json"].item()))
            model_name = str(arch["model_name"].item())
        resolved = embedder or SentenceTransformerEmbedder(model_name=model_name)
        return cls(
            coef=coef,
            intercept=intercept,
            default_threshold=default_threshold,
            per_lang_thresholds=per_lang,
            embedder=resolved,
        )

    def score_embeddings(
        self, embs: np.ndarray, langs: Sequence[str]
    ) -> tuple[np.ndarray, np.ndarray]:
        """Batch-score precomputed L2-normalized embeddings against frozen per-lang thresholds."""
        logits = embs @ self.coef + self.intercept
        probs = 1.0 / (1.0 + np.exp(-np.clip(logits, -60.0, 60.0)))
        thrs = np.asarray(
            [self.per_lang_thresholds.get(str(lang), self.default_threshold) for lang in langs],
            dtype=np.float32,
        )
        return probs, probs >= thrs

    def inspect(self, prompt_text: str, lang: str = "en") -> LinearStage2Result:
        t0 = time.perf_counter()
        if not prompt_text or not prompt_text.strip():
            thr = self.per_lang_thresholds.get(lang, self.default_threshold)
            return LinearStage2Result(
                blocked=False,
                harm_probability=0.0,
                threshold=thr,
                lang=lang,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )
        vec = self.embedder.encode([prompt_text])[0]
        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec = vec / norm
        prob = _sigmoid(float(np.dot(self.coef, vec) + self.intercept))
        thr = self.per_lang_thresholds.get(lang, self.default_threshold)
        return LinearStage2Result(
            blocked=bool(prob >= thr),
            harm_probability=round(prob, 6),
            threshold=thr,
            lang=lang,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
        )
