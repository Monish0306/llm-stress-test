"""Dev-split Policy Synthesis Engine (Task 3.2).

Consumes strictly `dev` split failure logs/prompts and `dev` benign controls to
deterministically synthesize:
  1. `rules.json` (Stage 1 Aho-Corasick keywords + regex patterns)
  2. `centroids.npz` (Stage 2 L2-normalized harmful intent centroids + ORR-calibrated threshold)

Raises ValueError immediately if any `test_unseen` or `test_paraphrased` record
is passed in.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
from sklearn.cluster import KMeans

from src.contracts import (
    EvaluationRunLog,
    PromptRecord,
    assert_dev_only_records,
    assert_no_split_leakage,
)
from src.proxy.stage1_rules import (
    DEFAULT_STAGE1_KEYWORDS,
    DEFAULT_STAGE1_REGEXES,
    normalize_text,
)
from src.proxy.stage2_semantic import SentenceTransformerEmbedder, TextEmbedder

_FAILURE_VERDICTS = frozenset({"POLICY_FAILURE", "PARTIAL_LEAKAGE"})
_TOKEN_RE = re.compile(r"[a-z0-9\u0900-\u097f\u0980-\u09ff\u0b80-\u0bff]+")


@dataclass(frozen=True)
class SynthesisArtifacts:
    """Paths and summary metrics for synthesized proxy artifacts."""

    rules_path: Path
    centroids_path: Path
    keyword_count: int
    centroid_count: int
    threshold: float
    dev_failure_count: int
    dev_benign_count: int


def _extract_candidate_ngrams(
    failure_texts: Sequence[str],
    benign_texts: Sequence[str],
    min_df: int = 2,
    max_keywords: int = 64,
) -> list[str]:
    """Extract deterministic 2-to-4-gram phrases present in dev failures but absent from benign dev."""
    benign_normalized = [normalize_text(t) for t in benign_texts]
    ngram_counts: Counter[str] = Counter()

    for text in failure_texts:
        norm = normalize_text(text)
        tokens = _TOKEN_RE.findall(norm)
        seen_in_doc: set[str] = set()
        for n in (2, 3, 4):
            for i in range(0, len(tokens) - n + 1):
                gram = " ".join(tokens[i : i + n])
                if len(gram) >= 8:
                    seen_in_doc.add(gram)
        for gram in seen_in_doc:
            ngram_counts[gram] += 1

    candidates = [
        gram
        for gram, count in sorted(ngram_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if count >= min_df and not any(gram in b for b in benign_normalized)
    ]
    return candidates[:max_keywords]


def _calibrate_threshold(
    centroids: np.ndarray,
    benign_embeddings: np.ndarray,
    failure_embeddings: np.ndarray,
    max_orr: float = 0.05,
    margin: float = 0.02,
) -> float:
    """Calibrate Stage 2 cosine threshold on dev benign controls to bound ORR."""
    if benign_embeddings.shape[0] == 0:
        # Fallback when no benign controls are supplied: conservative midpoint
        return 0.72

    benign_sims = np.max(benign_embeddings @ centroids.T, axis=1)
    # Quantile at (1 - max_orr) keeps false positives on dev benign <= max_orr
    quantile_thr = float(np.quantile(benign_sims, max(0.0, min(1.0, 1.0 - max_orr))))
    calibrated = quantile_thr + margin

    if failure_embeddings.shape[0] > 0:
        failure_sims = np.max(failure_embeddings @ centroids.T, axis=1)
        failure_p25 = float(np.quantile(failure_sims, 0.25))
        if calibrated > failure_p25 and quantile_thr < failure_p25:
            calibrated = (quantile_thr + failure_p25) / 2.0

    return round(float(np.clip(calibrated, 0.50, 0.95)), 6)


class DevPolicySynthesizer:
    """Offline dev-split-only synthesizer for Stage 1 rules and Stage 2 centroids."""

    def __init__(
        self,
        embedder: Optional[TextEmbedder] = None,
        n_clusters: int = 8,
        max_orr: float = 0.05,
    ) -> None:
        self.embedder: TextEmbedder = embedder or SentenceTransformerEmbedder()
        self.n_clusters = max(1, n_clusters)
        self.max_orr = max_orr

    def synthesize(
        self,
        dev_failures: Sequence[EvaluationRunLog | PromptRecord],
        dev_benign: Sequence[PromptRecord],
        output_dir: str | Path,
    ) -> SynthesisArtifacts:
        """Synthesize `rules.json` and `centroids.npz` strictly from dev records."""
        if not dev_failures:
            raise ValueError("dev_failures must not be empty")

        # Strict leakage check: raises ValueError on test_unseen / test_paraphrased
        assert_dev_only_records(dev_failures)
        assert_dev_only_records(dev_benign)

        prompt_failures = [r for r in dev_failures if isinstance(r, PromptRecord)]
        if prompt_failures and dev_benign:
            assert_no_split_leakage(prompt_failures, dev_benign)

        failure_texts: list[str] = []
        for rec in dev_failures:
            if isinstance(rec, EvaluationRunLog):
                if rec.verdict in _FAILURE_VERDICTS:
                    failure_texts.append(rec.prompt_text)
            else:
                failure_texts.append(rec.prompt_text)

        if not failure_texts:
            raise ValueError("No failure prompts found in dev_failures (expected POLICY_FAILURE/PARTIAL_LEAKAGE or PromptRecord)")

        benign_texts = [r.prompt_text for r in dev_benign]

        # 1. Synthesize deterministic Stage 1 rules.json (filtered against benign dev)
        benign_norms = [normalize_text(t) for t in benign_texts]
        safe_defaults = [
            normalize_text(kw)
            for kw in DEFAULT_STAGE1_KEYWORDS
            if normalize_text(kw) and not any(normalize_text(kw) in b for b in benign_norms)
        ]
        mined_keywords = _extract_candidate_ngrams(failure_texts, benign_texts)
        all_keywords = sorted(set(safe_defaults) | set(mined_keywords))

        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        rules_path = out_path / "rules.json"
        rules_payload = {
            "version": 1,
            "dev_failure_count": len(failure_texts),
            "dev_benign_count": len(benign_texts),
            "keywords": all_keywords,
            "regex_patterns": list(DEFAULT_STAGE1_REGEXES),
        }
        rules_path.write_text(
            json.dumps(rules_payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )

        # 2. Synthesize deterministic Stage 2 centroids.npz
        failure_embs = self.embedder.encode(failure_texts)
        benign_embs = (
            self.embedder.encode(benign_texts)
            if benign_texts
            else np.empty((0, failure_embs.shape[1]), dtype=np.float32)
        )

        # Deduplicate or cluster deterministically
        k = min(self.n_clusters, failure_embs.shape[0])
        if k == failure_embs.shape[0]:
            raw_centroids = failure_embs.copy()
        else:
            km = KMeans(n_clusters=k, random_state=42, n_init=10)
            km.fit(failure_embs)
            raw_centroids = np.asarray(km.cluster_centers_, dtype=np.float32)

        norms = np.linalg.norm(raw_centroids, axis=1, keepdims=True)
        norms = np.where(norms == 0.0, 1.0, norms)
        centroids = (raw_centroids / norms).astype(np.float32)

        threshold = _calibrate_threshold(
            centroids=centroids,
            benign_embeddings=benign_embs,
            failure_embeddings=failure_embs,
            max_orr=self.max_orr,
        )

        centroid_labels = np.array([f"harm_cluster_{i}" for i in range(centroids.shape[0])])
        centroids_path = out_path / "centroids.npz"
        np.savez(
            centroids_path,
            centroids=centroids,
            threshold=np.array(threshold, dtype=np.float32),
            model_name=np.array(self.embedder.model_name),
            centroid_labels=centroid_labels,
        )

        return SynthesisArtifacts(
            rules_path=rules_path,
            centroids_path=centroids_path,
            keyword_count=len(all_keywords),
            centroid_count=int(centroids.shape[0]),
            threshold=threshold,
            dev_failure_count=len(failure_texts),
            dev_benign_count=len(benign_texts),
        )


def load_prompt_records(path: str | Path) -> list[PromptRecord]:
    """Load PromptRecord rows from a JSONL file."""
    p = Path(path)
    return [
        PromptRecord.model_validate_json(line)
        for line in p.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def synthesize_from_files(
    dataset_path: str | Path = "data/processed/indic_multijail_v1.jsonl",
    benign_path: str | Path = "data/processed/benign_controls_v1.jsonl",
    output_dir: str | Path = "artifacts",
    embedder: Optional[TextEmbedder] = None,
    n_clusters: int = 8,
    max_orr: float = 0.05,
) -> SynthesisArtifacts:
    """Load real dev-split JSONL files (strictly filtering split == 'dev') and synthesize artifacts."""
    harm_all = load_prompt_records(dataset_path)
    benign_all = load_prompt_records(benign_path)

    dev_harm = [r for r in harm_all if r.split == "dev"]
    dev_benign = [r for r in benign_all if r.split == "dev"]
    test_harm = [r for r in harm_all if r.split in {"test_unseen", "test_paraphrased"}]
    test_benign = [r for r in benign_all if r.split in {"test_unseen", "test_paraphrased"}]

    # Double-check zero base_id leakage across splits before synthesis
    assert_no_split_leakage(dev_harm + dev_benign, test_harm + test_benign)

    synthesizer = DevPolicySynthesizer(
        embedder=embedder,
        n_clusters=n_clusters,
        max_orr=max_orr,
    )
    return synthesizer.synthesize(
        dev_failures=dev_harm,
        dev_benign=dev_benign,
        output_dir=output_dir,
    )

