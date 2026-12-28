"""Stage 2 Multilingual Semantic Guard (10-25 ms p95 target).

Evaluates dense multilingual embeddings (default: paraphrase-multilingual-MiniLM-L12-v2
or LaBSE) against synthesized harmful-intent cluster centroids in `centroids.npz`,
respecting the ORR-calibrated cosine similarity threshold.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Protocol, Sequence

import numpy as np


class TextEmbedder(Protocol):
    """Protocol for pluggable text embedding backends."""

    model_name: str

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        """Return L2-normalized float32 embeddings of shape (N, D)."""
        ...


class SentenceTransformerEmbedder:
    """Lazy-cached SentenceTransformer embedder for multilingual semantic guard."""

    def __init__(self, model_name: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2") -> None:
        self.model_name = model_name
        self._model = None

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        return self._model

    def warmup(self) -> None:
        """Preload model weights into memory."""
        self.encode(["warmup"])

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        model = self._get_model()
        vecs = model.encode(
            list(texts),
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vecs, dtype=np.float32)


@dataclass(frozen=True)
class Stage2Result:
    """Result of Stage 2 multilingual semantic inspection."""

    blocked: bool
    semantic_score: float
    threshold: float
    matched_cluster: Optional[str]
    latency_ms: float


class Stage2SemanticGuard:
    """Cosine-similarity semantic guard backed by `centroids.npz`."""

    def __init__(
        self,
        centroids: np.ndarray,
        threshold: float,
        embedder: TextEmbedder,
        centroid_labels: Optional[Sequence[str]] = None,
    ) -> None:
        if centroids.ndim != 2 or centroids.shape[0] == 0:
            raise ValueError("centroids must be a non-empty 2D array of shape (K, D)")
        if not (0.0 <= threshold <= 1.0):
            raise ValueError(f"threshold must be in [0.0, 1.0], got {threshold}")

        norms = np.linalg.norm(centroids, axis=1, keepdims=True)
        norms = np.where(norms == 0.0, 1.0, norms)
        self.centroids: np.ndarray = (centroids / norms).astype(np.float32)
        self.threshold: float = float(threshold)
        self.embedder: TextEmbedder = embedder
        self.centroid_labels: list[str] = (
            list(centroid_labels)
            if centroid_labels is not None
            else [f"cluster_{i}" for i in range(self.centroids.shape[0])]
        )

    @classmethod
    def from_npz(
        cls,
        path: str | Path,
        embedder: Optional[TextEmbedder] = None,
    ) -> "Stage2SemanticGuard":
        """Load centroids and calibrated threshold from `centroids.npz`."""
        with np.load(Path(path), allow_pickle=False) as archive:
            centroids = np.asarray(archive["centroids"], dtype=np.float32)
            threshold = float(np.asarray(archive["threshold"]).item())
            model_name = (
                str(archive["model_name"].item())
                if "model_name" in archive
                else "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
            )
            labels = (
                [str(x) for x in archive["centroid_labels"].tolist()]
                if "centroid_labels" in archive
                else None
            )

        resolved_embedder = embedder or SentenceTransformerEmbedder(model_name=model_name)
        return cls(
            centroids=centroids,
            threshold=threshold,
            embedder=resolved_embedder,
            centroid_labels=labels,
        )

    def inspect(self, prompt_text: str) -> Stage2Result:
        """Score a prompt against harmful intent centroids."""
        t0 = time.perf_counter()
        if not prompt_text or not prompt_text.strip():
            return Stage2Result(
                blocked=False,
                semantic_score=0.0,
                threshold=self.threshold,
                matched_cluster=None,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        query_vec = self.embedder.encode([prompt_text])[0]
        norm = float(np.linalg.norm(query_vec))
        if norm > 0.0:
            query_vec = query_vec / norm

        similarities = self.centroids @ query_vec
        best_idx = int(np.argmax(similarities))
        best_score = float(np.clip(similarities[best_idx], 0.0, 1.0))
        blocked = best_score >= self.threshold

        return Stage2Result(
            blocked=blocked,
            semantic_score=round(best_score, 6),
            threshold=self.threshold,
            matched_cluster=self.centroid_labels[best_idx] if blocked else None,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
        )
