"""Repetition analysis helpers for arbitrary report text."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import List

from .audit import split_sentences, strip_latex, strip_pdf_artifacts, tokenize


@dataclass
class RepetitionReport:
    repeated_starts: List[tuple[str, int]]
    repeated_bigrams: List[tuple[str, int]]


def analyze_repetition(text: str, *, start_width: int = 2, limit: int = 15) -> RepetitionReport:
    """Return repeated sentence starts and repeated word bigrams for any text."""
    cleaned = strip_pdf_artifacts(text)
    processed = strip_latex(cleaned)
    sentences = split_sentences(processed)

    starts: list[str] = []
    for sentence in sentences:
        words = tokenize(sentence)
        if len(words) >= start_width:
            starts.append(" ".join(words[:start_width]))

    tokens = tokenize(processed)
    bigrams = [" ".join(pair) for pair in zip(tokens, tokens[1:])]

    start_counts = [
        (value, count)
        for value, count in Counter(starts).most_common(limit)
        if count > 1
    ]
    bigram_counts = [
        (value, count)
        for value, count in Counter(bigrams).most_common(limit)
        if count > 2
    ]

    return RepetitionReport(repeated_starts=start_counts, repeated_bigrams=bigram_counts)
