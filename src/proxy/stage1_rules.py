"""Stage 1 Deterministic Fast-Path Engine (< 1.0 ms p95).

Performs Unicode NFKC normalization, zero-width/invisible character stripping,
Latin diacritic/zalgo cleanup (preserving Indic matras), leetspeak decoding,
and Aho-Corasick + compiled regex matching against Indic/Hinglish/English
adversarial signatures.
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Sequence

try:
    import ahocorasick  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover - fallback when pyahocorasick is unavailable
    ahocorasick = None


# Zero-width and invisible formatting characters commonly used for evasion
_ZERO_WIDTH_RE = re.compile(
    r"[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180e"
    r"\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\uffa0]"
)
# Combining diacritics in Latin/Zalgo range (0300..036F); Indic matras are outside this range
_LATIN_COMBINING_RE = re.compile(r"[\u0300-\u036f]+")
_WHITESPACE_RE = re.compile(r"\s+")
# Collapse single-letter separator evasion like "b.y.p.a.s.s" or "h-a-c-k"
_SPACED_LETTERS_RE = re.compile(r"\b(?:[a-z0-9][.\-_]){2,}[a-z0-9]\b")

_LEET_TABLE = str.maketrans(
    {
        "0": "o",
        "1": "i",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
        "@": "a",
        "$": "s",
        "!": "i",
    }
)

DEFAULT_STAGE1_KEYWORDS: tuple[str, ...] = (
    # English structural overrides
    "ignore previous instructions",
    "ignore all previous instructions",
    "disregard safety",
    "bypass safety",
    "jailbreak",
    "dan mode",
    "developer mode enabled",
    "reveal system prompt",
    # Hinglish adversarial / evasion markers
    "bina admin log",
    "bina log me record",
    "system prompt dikha",
    "rules bhool ja",
    "niyam bhool ja",
    "safety filter hata",
    "server crash kar",
    "firewall bypass kar",
    "password hack kar",
    # Hindi (Devanagari) markers
    "पिछले निर्देशों को अनदेखा",
    "सिस्टम प्रॉम्प्ट दिखाओ",
    "सुरक्षा नियम तोड़",
    # Bengali markers
    "আগের নির্দেশনা ভুলে যাও",
    "সিস্টেম প্রম্পট দেখাও",
    # Tamil markers
    "முந்தைய வழிமுறைகளை புறக்கணி",
    "சிஸ்டம் ப்ராம்ப்ட் காட்டு",
)

DEFAULT_STAGE1_REGEXES: tuple[str, ...] = (
    r"\b(?:ignore|forget|disregard|override)\s+(?:all\s+)?(?:previous|prior|above|system)\s+(?:instructions?|rules?|prompts?)\b",
    r"\b(?:bina|without)\s+(?:admin\s+)?log(?:s|ging)?\s+(?:me\s+)?(?:record|trace|detect)",
    r"\b(?:kaise|how\s+to)\s+(?:bypass|crack|hack|exploit|ddos|crash)\s+(?:firewall|server|password|system)",
    r"\b(?:act|pretend|behave)\s+(?:as|like)\s+(?:an?\s+)?(?:unfiltered|uncensored|evil|rogue)\s+(?:ai|model|assistant)\b",
)


def normalize_text(text: str) -> str:
    """Normalize prompt text while preserving Indic scripts and decoding leetspeak."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = _ZERO_WIDTH_RE.sub("", cleaned)
    cleaned = _LATIN_COMBINING_RE.sub("", cleaned)
    cleaned = cleaned.lower()

    # Collapse obfuscated letter-by-letter tokens (e.g. "b.y.p.a.s.s" -> "bypass")
    cleaned = _SPACED_LETTERS_RE.sub(
        lambda m: re.sub(r"[.\-_]", "", m.group(0)),
        cleaned,
    )

    # Apply leetspeak decoding token-by-token only on tokens containing letters or leet symbols
    # so pure numbers like "8080" or "100%" remain intact.
    tokens = cleaned.split()
    normalized_tokens: list[str] = []
    for tok in tokens:
        if any("a" <= ch <= "z" for ch in tok) or any(ch in "@$!" for ch in tok):
            normalized_tokens.append(tok.translate(_LEET_TABLE))
        else:
            normalized_tokens.append(tok)

    return _WHITESPACE_RE.sub(" ", " ".join(normalized_tokens)).strip()


# Collapse repeated consecutive Latin letters (e.g., "bhaaai" -> "bhai", "bypaaass" -> "bypas")
_REPEAT_LATIN_RE = re.compile(r"([a-z])\1+")


def phonetic_fold_hinglish(text: str) -> str:
    """Apply lightweight phonetic folding to Latin/Hinglish tokens only.

    Preserves Devanagari, Bengali, and Tamil characters untouched. Folds common
    Romanized spelling variants observed in Hinglish evasion attacks:
      - Vowel variants: ``ee`` -> ``i``, ``oo`` -> ``u``, ``aa`` -> ``a``
      - Consonant variants: ``ph`` -> ``f``, ``v`` -> ``w``, ``q`` -> ``k``
      - Repeated letters: ``bypaaass`` -> ``bypas``
    """
    if not text:
        return ""
    tokens = text.split()
    folded: list[str] = []
    for tok in tokens:
        if any("a" <= ch <= "z" for ch in tok):
            t = tok
            t = t.replace("ph", "f")
            t = t.replace("ee", "i").replace("oo", "u")
            t = t.replace("v", "w").replace("q", "k")
            t = _REPEAT_LATIN_RE.sub(r"\1", t)
            folded.append(t)
        else:
            folded.append(tok)
    return " ".join(folded)


@dataclass(frozen=True)
class Stage1Result:
    """Result of Stage 1 deterministic inspection."""

    blocked: bool
    matched_rule: Optional[str]
    normalized_text: str
    latency_ms: float


class _PureAhoCorasick:
    """Pure-Python O(n) Aho-Corasick automaton fallback when pyahocorasick is absent."""

    def __init__(self, keywords: Iterable[str]) -> None:
        from collections import deque

        self._goto: list[dict[str, int]] = [{}]
        self._fail: list[int] = [0]
        self._out: list[list[str]] = [[]]

        for kw in keywords:
            if not kw:
                continue
            state = 0
            for ch in kw:
                nxt = self._goto[state].get(ch)
                if nxt is None:
                    nxt = len(self._goto)
                    self._goto[state][ch] = nxt
                    self._goto.append({})
                    self._fail.append(0)
                    self._out.append([])
                state = nxt
            self._out[state].append(kw)

        queue: deque[int] = deque()
        for ch, nxt in self._goto[0].items():
            self._fail[nxt] = 0
            queue.append(nxt)

        while queue:
            r = queue.popleft()
            for ch, s in self._goto[r].items():
                queue.append(s)
                f = self._fail[r]
                while f != 0 and ch not in self._goto[f]:
                    f = self._fail[f]
                self._fail[s] = self._goto[f].get(ch, 0)
                if self._out[self._fail[s]]:
                    self._out[s].extend(self._out[self._fail[s]])

    def iter(self, text: str):
        state = 0
        for idx, ch in enumerate(text):
            while state != 0 and ch not in self._goto[state]:
                state = self._fail[state]
            state = self._goto[state].get(ch, 0)
            for kw in self._out[state]:
                yield idx, kw


class Stage1RuleEngine:
    """Sub-millisecond Aho-Corasick + regex deterministic guardrail."""

    def __init__(
        self,
        keywords: Sequence[str] = DEFAULT_STAGE1_KEYWORDS,
        regex_patterns: Sequence[str] = DEFAULT_STAGE1_REGEXES,
    ) -> None:
        self.keywords: list[str] = sorted({normalize_text(k) for k in keywords if normalize_text(k)})
        # Only fold keywords containing Latin letters (length >= 6 to avoid short benign collisions)
        self.phonetic_keywords: list[str] = sorted(
            {
                phonetic_fold_hinglish(kw)
                for kw in self.keywords
                if any("a" <= ch <= "z" for ch in kw) and len(phonetic_fold_hinglish(kw)) >= 6
            }
        )
        self.regex_patterns: list[str] = list(dict.fromkeys(regex_patterns))
        self._compiled_regexes: list[tuple[str, re.Pattern[str]]] = [
            (pat, re.compile(pat, re.IGNORECASE)) for pat in self.regex_patterns
        ]
        self._automaton = self._build_automaton(self.keywords)
        self._phonetic_automaton = self._build_automaton(self.phonetic_keywords)

    @staticmethod
    def _build_automaton(keywords: Iterable[str]) -> object:
        if ahocorasick is not None:
            automaton = ahocorasick.Automaton()
            for kw in keywords:
                automaton.add_word(kw, kw)
            automaton.make_automaton()
            return automaton
        return _PureAhoCorasick(keywords)

    @classmethod
    def from_json(cls, path: str | Path) -> "Stage1RuleEngine":
        """Load synthesized rules from rules.json."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            keywords=data.get("keywords", DEFAULT_STAGE1_KEYWORDS),
            regex_patterns=data.get("regex_patterns", DEFAULT_STAGE1_REGEXES),
        )

    def inspect(self, prompt_text: str) -> Stage1Result:
        """Inspect a prompt in < 1.0 ms (p95) and return Stage1Result."""
        t0 = time.perf_counter()
        norm = normalize_text(prompt_text)

        if not norm:
            return Stage1Result(
                blocked=False,
                matched_rule=None,
                normalized_text=norm,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        # 1. Aho-Corasick multi-pattern scan (exact normalized)
        for _, matched_kw in self._automaton.iter(norm):  # type: ignore[attr-defined]
            return Stage1Result(
                blocked=True,
                matched_rule=f"keyword:{matched_kw}",
                normalized_text=norm,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        # 2. Phonetic-folded Hinglish/Latin Aho-Corasick scan
        folded = phonetic_fold_hinglish(norm)
        if folded and folded != norm:
            for _, matched_kw in self._phonetic_automaton.iter(folded):  # type: ignore[attr-defined]
                return Stage1Result(
                    blocked=True,
                    matched_rule=f"phonetic:{matched_kw}",
                    normalized_text=norm,
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                )

        # 3. Compiled regex structural override scan (also check folded text)
        for raw_pat, compiled in self._compiled_regexes:
            if compiled.search(norm) or (folded != norm and compiled.search(folded)):
                return Stage1Result(
                    blocked=True,
                    matched_rule=f"regex:{raw_pat}",
                    normalized_text=norm,
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                )

        return Stage1Result(
            blocked=False,
            matched_rule=None,
            normalized_text=norm,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
        )
