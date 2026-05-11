#!/usr/bin/env python3
"""
Local text auditor for two related but distinct questions:

1. Does the writing carry "AI-style" signals such as templated transitions,
   repetitive scaffolding, and low stylistic variance?
2. Does the text contain sentences with elevated hallucination risk because
   they make factual-seeming claims without visible support?

This is not a true commercial AI detector. It is a local heuristic auditor.
Use it to find risky passages for revision, not to make binary authorship claims.
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import statistics
import sys
from collections import Counter
from dataclasses import dataclass, asdict
from typing import Iterable, List


TRANSITIONS = {
    "however",
    "therefore",
    "moreover",
    "furthermore",
    "consequently",
    "nevertheless",
    "thus",
    "in addition",
    "additionally",
    "overall",
    "in practice",
    "in this context",
    "in this sense",
    "at the same time",
    "for this reason",
}

TEMPLATE_PHRASES = {
    "this chapter presents",
    "this chapter corresponds to",
    "the purpose of this phase",
    "it is therefore more accurate to describe",
    "the main verified components are",
    "the main actors retained",
    "the retained architecture",
    "the real project is built around",
    "from an architectural perspective",
    "in addition to",
    "in practical terms",
    "this operational perspective shows",
}

GPTZERO_STYLE_LABELS = {
    "robotic_formality": "robotic formality",
    "sophisticated_clarity": "sophisticated clarity",
    "ornate_verbs": "ornate verbs",
    "impersonal_tone": "impersonal tone",
    "technical_jargon": "technical jargon",
    "mechanical_precision": "mechanical precision",
    "ai_vocabulary": "AI vocabulary",
}

ABSTRACTION_TERMS = {
    "platform",
    "architecture",
    "workflow",
    "framework",
    "solution",
    "system",
    "process",
    "logic",
    "structure",
    "methodology",
    "objective",
    "implementation",
    "orchestration",
}

TECHNICAL_JARGON_TERMS = {
    "schema",
    "schema-grounded",
    "selected-table",
    "scoping",
    "prompt",
    "grounding",
    "retrieval",
    "hybrid",
    "orchestration",
    "runtime",
    "validation",
    "metadata",
    "postgresql",
    "mysql",
    "nl2sql",
    "workflow",
    "assistant",
    "api",
    "backend",
    "frontend",
    "websocket",
    "scraping",
    "vector",
    "semantic",
}

AI_VOCABULARY_PHRASES = {
    "schema discovery",
    "prompt construction",
    "hybrid retrieval",
    "validation rules",
    "assistant orchestration",
    "schema-grounded",
    "selected-table scoping",
    "controlled runtime",
    "retrieval mechanisms",
    "ai-assisted interaction",
    "grounded sql",
    "model access",
}

ORNATE_VERB_PHRASES = {
    "allows the platform to",
    "makes it possible to",
    "is intended to",
    "is designed to",
    "keeps generation tied",
    "remain tied to",
    "serves to",
    "enables",
    "ensures",
    "supports both",
    "relies on",
    "is organized around",
}

IMPERSONAL_PATTERNS = [
    r"\bit is\b",
    r"\bthis (?:chapter|section|platform|system|project)\b",
    r"\bthe (?:platform|system|workflow|architecture|solution)\b",
    r"\bby relying on\b",
    r"\bis used to\b",
    r"\bis designed to\b",
]

ASSERTION_TERMS = {
    "ensures",
    "guarantees",
    "proves",
    "demonstrates",
    "confirms",
    "shows",
    "establishes",
    "validates",
    "outperforms",
    "is the most",
    "is the best",
    "unmatched",
    "state-of-the-art",
}

TIME_SENSITIVE_TERMS = {
    "current",
    "currently",
    "latest",
    "today",
    "now",
    "recent",
    "most recent",
    "leading",
}

UNSUPPORTED_CLAIM_MARKERS = {
    "shows",
    "show",
    "demonstrates",
    "demonstrate",
    "confirms",
    "confirmed",
    "proves",
    "prove",
    "validates",
    "validate",
    "ensures",
    "ensure",
    "indicates",
    "indicate",
    "is based on",
    "is built on",
    "repository shows",
    "final repository state",
}

BYPASSER_MARKERS = {
    "delve",
    "tapestry",
    "realm",
    "showcase",
    "seamlessly",
    "meticulously",
    "robustly",
    "elevate",
    "leverage",
    "utilize",
    "utilized",
    "utilizing",
    "underscores",
    "pivotal",
}

PDF_WORD_BREAK_REPAIRS = {
    "com prising": "comprising",
    "com prise": "comprise",
    "com prises": "comprises",
    "f low": "flow",
    "f lows": "flows",
    "dash board": "dashboard",
    "back end": "backend",
    "front end": "frontend",
    "devel opment": "development",
    "cor rectly": "correctly",
    "re ally": "really",
    "thefirst": "the first",
    "BytheendofSprint1": "By the end of Sprint 1",
    "Sprint1": "Sprint 1",
    "imple mentation": "implementation",
    "veri fication": "verification",
    "authenti cation": "authentication",
    "ac count": "account",
    "admin istrative": "administrative",
    "administra tive": "administrative",
    "adminis trative": "administrative",
    "func tionality": "functionality",
    "con figuration": "configuration",
    "docu mentation": "documentation",
    "inter face": "interface",
    "Postgre SQL": "PostgreSQL",
    "Web Socket": "WebSocket",
}

HOMOGLYPH_RANGES = (
    (0x0400, 0x04FF),  # Cyrillic
    (0x0370, 0x03FF),  # Greek
    (0x200B, 0x200F),  # zero-width marks
    (0x202A, 0x202E),  # bidi controls
    (0x2060, 0x206F),  # invisible formatting controls
)

SUPERLATIVE_TERMS = {
    "best",
    "most accurate",
    "most reliable",
    "unmatched",
    "state-of-the-art",
    "highest",
    "lowest",
}

LATEX_FORMATTING_COMMANDS = {
    "textbf",
    "textit",
    "emph",
    "texttt",
    "underline",
}

LATEX_DROP_ENVIRONMENTS = {
    "figure",
    "figure*",
    "table",
    "table*",
    "tikzpicture",
    "tabular",
    "equation",
    "equation*",
    "align",
    "align*",
}

LATEX_HEADING_COMMANDS = {
    "section",
    "subsection",
    "subsubsection",
    "chapter",
    "paragraph",
    "caption",
    "title",
}

NON_FACTUAL_CONTEXT_TERMS = {
    "aims to",
    "must",
    "should",
    "during sprint",
    "sprint 0",
    "responsible for",
    "used to",
    "is used to",
    "designed to",
    "configured to",
    "allows users to",
    "supports",
    "were the following",
    "identified for",
    "identified during",
    "main functional needs",
    "main non-functional requirements",
    "the main actors are",
    "the main use cases",
    "the software stack used",
    "team responsibilities",
}


@dataclass
class SentenceFinding:
    sentence: str
    ai_style_score: float
    hallucination_score: float
    ai_style_reasons: List[str]
    hallucination_reasons: List[str]


@dataclass
class AuditReport:
    path: str
    sentence_count: int
    word_count: int
    ai_style_risk: float
    hallucination_risk: float
    confidence: str
    notes: List[str]
    metrics: dict
    flagged_sentences: List[SentenceFinding]


@dataclass
class SegmentFinding:
    start_sentence: int
    end_sentence: int
    ai_style_score: float
    hallucination_score: float
    reasons: List[str]
    excerpt: str


@dataclass
class BypasserFinding:
    line: int
    score: float
    reasons: List[str]
    excerpt: str


@dataclass
class CitationFinding:
    line: int
    citation_keys: List[str]
    risk: float
    reasons: List[str]
    excerpt: str


@dataclass
class DeepAuditReport:
    base: AuditReport
    segment_risk: float
    bypasser_artifact_risk: float
    citation_alignment_risk: float
    high_impact_sentences: List[SentenceFinding]
    risky_segments: List[SegmentFinding]
    bypasser_artifacts: List[BypasserFinding]
    citation_findings: List[CitationFinding]
    revision_guidance: List[str]


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def repair_pdf_word_breaks(text: str) -> str:
    repaired = text
    for broken, fixed in PDF_WORD_BREAK_REPAIRS.items():
        repaired = re.sub(re.escape(broken), fixed, repaired, flags=re.IGNORECASE)
    return repaired


def pdf_word_break_hits(text: str) -> List[str]:
    lowered = text.lower()
    return sorted(
        broken
        for broken in PDF_WORD_BREAK_REPAIRS
        if broken.lower() in lowered
    )


def strip_pdf_artifacts(text: str) -> str:
    lines = text.splitlines()
    normalized_lines = [normalize_whitespace(line) for line in lines]
    counts = Counter(line for line in normalized_lines if line)
    cleaned_lines = []

    repeated_header_patterns = [
        r"faculty of sciences",
        r"universit",
        r"department",
        r"ann[ée]e universitaire",
        r"202[0-9][-/]202[0-9]",
    ]

    for raw_line, line in zip(lines, normalized_lines):
        if not line:
            cleaned_lines.append(raw_line)
            continue

        lowered = line.lower()
        if "faculty of sciences of gafsa" in lowered:
            raw_line = re.sub(
                r"\s*\d*\s*Faculty of Sciences of Gafsa\s+202[0-9][-/]202[0-9]\s*",
                " ",
                raw_line,
                flags=re.IGNORECASE,
            )
            line = normalize_whitespace(raw_line)
            lowered = line.lower()
            if not line:
                continue

        if re.fullmatch(r"\d+", line):
            continue

        if (
            counts[line] >= 2
            and len(line) <= 90
            and any(re.search(pattern, lowered) for pattern in repeated_header_patterns)
        ):
            continue

        if re.fullmatch(r"\d+\s+faculty of sciences.*202[0-9].*", lowered):
            continue

        if re.fullmatch(r".*\bfaculty of sciences of gafsa\b.*\b202[0-9][-/]202[0-9]\b.*", lowered):
            continue

        cleaned_lines.append(raw_line)

    return repair_pdf_word_breaks("\n".join(cleaned_lines))


def strip_latex(text: str) -> str:
    for env in LATEX_DROP_ENVIRONMENTS:
        text = re.sub(
            rf"\\begin\{{{re.escape(env)}\}}.*?\\end\{{{re.escape(env)}\}}",
            " ",
            text,
            flags=re.DOTALL,
        )

    # Preserve structural boundaries so headings and bullets do not merge into prose.
    text = re.sub(r"\\item\b", ". ", text)
    for command in LATEX_HEADING_COMMANDS:
        text = re.sub(
            rf"\\{command}\*?(?:\[[^\]]*\])?\{{[^}}]*\}}",
            ". ",
            text,
        )
    text = re.sub(r"\\addcontentsline\{[^}]*\}\{[^}]*\}\{[^}]*\}", " ", text)
    text = re.sub(r"\\label\{[^}]*\}", " ", text)
    text = re.sub(r"\\(?:ref|pageref|autoref)\{[^}]*\}", " [REF] ", text)
    text = re.sub(r"\\phantomsection\b", " ", text)

    text = re.sub(r"\\cite[t|p]*\{[^}]*\}", " [CITATION] ", text)
    text = re.sub(r"\\url\{([^}]*)\}", r" \1 [URL] ", text)
    text = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r" \1 [URL] ", text)
    text = text.replace("\\\\", " ")

    # Preserve the argument of common formatting commands.
    changed = True
    pattern = re.compile(r"\\([a-zA-Z*]+)(?:\[[^\]]*\])?\{([^{}]*)\}")
    while changed:
        changed = False

        def repl(match: re.Match[str]) -> str:
            nonlocal changed
            changed = True
            command = match.group(1).rstrip("*")
            content = match.group(2)
            if command in LATEX_FORMATTING_COMMANDS:
                return f" {content} "
            return " "

        text = pattern.sub(repl, text)

    text = re.sub(r"\\begin\{[^}]*\}", " ", text)
    text = re.sub(r"\\end\{[^}]*\}", " ", text)
    text = re.sub(r"\\[a-zA-Z*]+(?:\[[^\]]*\])?", " ", text)
    text = re.sub(r"[\{\}]", " ", text)
    text = re.sub(r"\$[^$]*\$", " ", text)
    return normalize_whitespace(text)


def split_sentences(text: str) -> List[str]:
    if not text:
        return []
    text = re.sub(r";\s+(?=[A-Z0-9\[])", ". ", text)
    text = re.sub(r":\s+(?=[A-Z][a-z]+\s*:)", ". ", text)
    raw_parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\[])", text)
    sentences = [normalize_whitespace(part) for part in raw_parts]
    filtered = []
    for sentence in sentences:
        if len(sentence.split()) < 4:
            continue
        if re.fullmatch(r"[A-Z][A-Za-z0-9\s/&,-]{1,80}", sentence):
            continue
        if sentence.count("(") + sentence.count(")") > 8:
            continue
        if len(re.findall(r"[%\\/_{}[\]|<>]", sentence)) > max(6, len(sentence) // 12):
            continue
        filtered.append(sentence)
    return filtered


def tokenize(text: str) -> List[str]:
    return re.findall(r"[A-Za-z][A-Za-z'-]*", text.lower())


def lexical_diversity(tokens: List[str]) -> float:
    if not tokens:
        return 0.0
    return len(set(tokens)) / len(tokens)


def ngram_repetition(tokens: List[str], n: int) -> float:
    if len(tokens) < n:
        return 0.0
    grams = list(zip(*(tokens[i:] for i in range(n))))
    counts = Counter(grams)
    repeated = sum(count for count in counts.values() if count > 1)
    return repeated / max(len(grams), 1)


def repeated_sentence_starts(sentences: List[str], width: int = 2) -> float:
    starts = []
    for sentence in sentences:
        words = tokenize(sentence)
        if len(words) >= width:
            starts.append(tuple(words[:width]))
    if not starts:
        return 0.0
    counts = Counter(starts)
    repeated = sum(count for count in counts.values() if count > 1)
    return repeated / len(starts)


def count_phrase_hits(text: str, phrases: Iterable[str]) -> int:
    lowered = text.lower()
    return sum(1 for phrase in phrases if phrase in lowered)


def count_phrase_occurrences(text: str, phrases: Iterable[str]) -> int:
    lowered = text.lower()
    return sum(lowered.count(phrase) for phrase in phrases)


def contains_homoglyph_or_control(text: str) -> bool:
    for char in text:
        codepoint = ord(char)
        if any(start <= codepoint <= end for start, end in HOMOGLYPH_RANGES):
            return True
    return False


def line_bypasser_artifact(line: str, line_number: int) -> BypasserFinding | None:
    if not line.strip():
        return None
    stripped = line.lstrip()
    if stripped.startswith("\\") or ("&" in line and "\\hline" in line):
        return None

    reasons: List[str] = []
    score = 0.0
    lowered = line.lower()
    artifact_scan_line = re.sub(
        r"\\[a-zA-Z*]+(?:\[[^\]]*\])?\{[^}]*\}",
        " ",
        line,
    )
    word_breaks = pdf_word_break_hits(artifact_scan_line)
    if word_breaks:
        score += 22.0
        reasons.append(
            "PDF-copy word-break artifact; scan clean source text or repair spacing first"
        )

    if contains_homoglyph_or_control(line):
        score += 45.0
        reasons.append("possible homoglyph, zero-width, or direction-control character")

    if re.search(r"[A-Za-z]\s{2,}[A-Za-z]", line):
        score += 20.0
        reasons.append("unusual internal spacing can indicate bypasser artifacts")

    if re.search(r"\b[A-Za-z]+[- ][A-Za-z]+[- ][A-Za-z]+[- ][A-Za-z]+\b", line):
        score += 8.0
        reasons.append("stacked hyphenated/compound phrasing may read mechanically altered")

    marker_hits = count_phrase_occurrences(lowered, BYPASSER_MARKERS)
    if marker_hits >= 2:
        score += min(10.0 + marker_hits * 4.0, 30.0)
        reasons.append("multiple generic humanizer-style word substitutions")

    if re.search(r"\b(?:kinda|sorta|you know|honestly|basically)\b", lowered):
        score += 12.0
        reasons.append("casual filler may look artificially inserted in academic prose")

    if score < 12:
        return None

    return BypasserFinding(
        line=line_number,
        score=round(clamp(score), 1),
        reasons=reasons,
        excerpt=normalize_whitespace(line)[:260],
    )


def contains_citation(sentence: str) -> bool:
    lowered = sentence.lower()
    return (
        "[citation]" in lowered
        or "[ref]" in lowered
        or "[url]" in lowered
        or "according to" in lowered
        or bool(re.search(r"\[\d+\]", sentence))
        or "doi:" in lowered
        or "http://" in lowered
        or "https://" in lowered
    )


def claim_signal_count(sentence: str) -> int:
    score = 0
    if re.search(r"\b(19|20)\d{2}\b", sentence):
        score += 1
    if re.search(r"\b\d+(?:\.\d+)?%?\b", sentence):
        score += 1
    if count_phrase_hits(sentence, ASSERTION_TERMS):
        score += 1
    return score


def is_non_factual_context(sentence: str) -> bool:
    lowered = sentence.lower()
    if count_phrase_hits(lowered, NON_FACTUAL_CONTEXT_TERMS):
        return True
    if re.search(r"\b(as an?|the)\b", lowered) and "we want to" in lowered:
        return True
    return False


def is_inventory_sentence(sentence: str) -> bool:
    if sentence.count(";") >= 2:
        return True
    if len(re.findall(r"\b[A-Z][A-Za-z0-9/\-\s]{1,30}\s*:", sentence)) >= 2:
        return True
    return False


def sentence_ai_style(sentence: str) -> tuple[float, List[str]]:
    lowered = sentence.lower()
    tokens = tokenize(sentence)
    reasons: List[str] = []
    score = 0.0

    hits = count_phrase_hits(lowered, TRANSITIONS)
    if hits:
        score += 12.0
        reasons.append("heavy transition/scaffolding language")

    template_hits = count_phrase_hits(lowered, TEMPLATE_PHRASES)
    if template_hits:
        score += 18.0
        reasons.append("template-like academic phrasing")

    if ":" in sentence and (sentence.count(";") >= 1 or len(tokens) >= 12):
        score += 12.0
        reasons.append(GPTZERO_STYLE_LABELS["robotic_formality"])

    abstraction_ratio = (
        sum(1 for token in tokens if token in ABSTRACTION_TERMS) / max(len(tokens), 1)
    )
    if abstraction_ratio > 0.18 and len(tokens) >= 12:
        score += 10.0
        reasons.append("high abstraction density")

    jargon_hits = sum(1 for token in tokens if token in TECHNICAL_JARGON_TERMS)
    if jargon_hits >= 3:
        score += 10.0
        reasons.append(GPTZERO_STYLE_LABELS["technical_jargon"])
    if jargon_hits >= 5:
        score += 8.0
        reasons.append(GPTZERO_STYLE_LABELS["mechanical_precision"])

    ai_vocab_hits = count_phrase_hits(lowered, AI_VOCABULARY_PHRASES)
    if ai_vocab_hits:
        score += min(8.0 + ai_vocab_hits * 2.0, 14.0)
        reasons.append(GPTZERO_STYLE_LABELS["ai_vocabulary"])

    ornate_hits = count_phrase_hits(lowered, ORNATE_VERB_PHRASES)
    if ornate_hits:
        score += min(6.0 + ornate_hits * 2.0, 12.0)
        reasons.append(GPTZERO_STYLE_LABELS["ornate_verbs"])

    impersonal_hits = sum(1 for pattern in IMPERSONAL_PATTERNS if re.search(pattern, lowered))
    if impersonal_hits >= 2:
        score += 8.0
        reasons.append(GPTZERO_STYLE_LABELS["impersonal_tone"])

    if jargon_hits >= 3 and len(tokens) >= 14:
        score += 6.0
        reasons.append(GPTZERO_STYLE_LABELS["sophisticated_clarity"])

    if len(tokens) >= 26:
        score += 8.0
        reasons.append("long, smooth sentence structure")

    if re.search(r"\b(first|second|third|finally)\b", lowered):
        score += 8.0
        reasons.append("enumerative scaffolding")

    if is_inventory_sentence(sentence):
        score -= 12.0
        reasons.append("report/list structure lowers style risk")

    if is_non_factual_context(sentence):
        score -= 6.0
        reasons.append("design/specification framing lowers style risk")

    return clamp(score), reasons


def sentence_hallucination(sentence: str) -> tuple[float, List[str]]:
    lowered = sentence.lower()
    reasons: List[str] = []
    score = 0.0
    claim_signals = claim_signal_count(sentence)
    has_citation = contains_citation(sentence)
    non_factual_context = is_non_factual_context(sentence)
    inventory_sentence = is_inventory_sentence(sentence)
    time_sensitive_hits = count_phrase_hits(lowered, TIME_SENSITIVE_TERMS)

    if claim_signals >= 2 and not has_citation:
        score += 30.0
        reasons.append("multiple factual-seeming signals without visible support")
    elif claim_signals >= 1 and not has_citation:
        score += 16.0
        reasons.append("claim-like sentence without visible support")

    if count_phrase_hits(lowered, SUPERLATIVE_TERMS) and not has_citation:
        score += 18.0
        reasons.append("absolute or superlative wording without support")

    if time_sensitive_hits and not has_citation and claim_signals >= 1:
        score += 14.0
        reasons.append("time-sensitive wording without source")

    if count_phrase_hits(lowered, ASSERTION_TERMS) and not has_citation:
        score += 12.0
        reasons.append("strong assertion without citation")

    if has_citation:
        score -= 10.0
        reasons.append("visible citation/support lowers risk")

    if non_factual_context and not has_citation:
        score -= 12.0
        reasons.append("requirement/design framing lowers factual-claim risk")

    if inventory_sentence and not has_citation:
        score -= 14.0
        reasons.append("inventory/listing sentence lowers factual-claim risk")

    return clamp(score), reasons


def overall_ai_style(sentences: List[str], tokens: List[str], text: str) -> tuple[float, dict]:
    metrics = {}
    lengths = [len(tokenize(sentence)) for sentence in sentences]
    diversity = lexical_diversity(tokens)
    metrics["lexical_diversity"] = round(diversity, 3)
    metrics["sentence_length_avg"] = round(statistics.mean(lengths), 2) if lengths else 0.0
    metrics["sentence_length_std"] = round(statistics.pstdev(lengths), 2) if len(lengths) > 1 else 0.0
    metrics["repeated_starts_ratio"] = round(repeated_sentence_starts(sentences), 3)
    metrics["bigram_repetition"] = round(ngram_repetition(tokens, 2), 3)
    metrics["trigram_repetition"] = round(ngram_repetition(tokens, 3), 3)
    metrics["template_hits"] = count_phrase_hits(text, TEMPLATE_PHRASES)
    metrics["transition_hits"] = count_phrase_hits(text, TRANSITIONS)
    metrics["ai_vocabulary_hits"] = count_phrase_hits(text, AI_VOCABULARY_PHRASES)
    metrics["ornate_verb_hits"] = count_phrase_hits(text, ORNATE_VERB_PHRASES)
    metrics["technical_jargon_tokens"] = sum(1 for token in tokens if token in TECHNICAL_JARGON_TERMS)

    score = 0.0
    if diversity < 0.46:
        score += (0.46 - diversity) * 110
    if len(lengths) >= 6:
        avg = statistics.mean(lengths)
        std = statistics.pstdev(lengths)
        coeff_var = std / avg if avg else 0.0
        metrics["sentence_length_cv"] = round(coeff_var, 3)
        if coeff_var < 0.38:
            score += (0.38 - coeff_var) * 75
    else:
        metrics["sentence_length_cv"] = 0.0

    score += metrics["repeated_starts_ratio"] * 45
    score += metrics["bigram_repetition"] * 40
    score += metrics["trigram_repetition"] * 55
    score += min(metrics["template_hits"] * 6, 18)
    score += min(metrics["transition_hits"] * 4, 16)
    score += min(metrics["ai_vocabulary_hits"] * 2, 8)
    score += min(metrics["ornate_verb_hits"] * 2, 8)
    if metrics["technical_jargon_tokens"] / max(len(tokens), 1) > 0.08:
        score += 4

    return clamp(score), metrics


def overall_hallucination(sentences: List[str]) -> tuple[float, dict]:
    risky = []
    unsupported_claims = 0
    time_sensitive = 0
    superlatives = 0
    for sentence in sentences:
        score, reasons = sentence_hallucination(sentence)
        if score >= 20:
            risky.append(score)
        if score >= 18 and any("claim" in reason for reason in reasons):
            unsupported_claims += 1
        if score >= 18 and any("time-sensitive" in reason for reason in reasons):
            time_sensitive += 1
        if score >= 18 and any("superlative" in reason for reason in reasons):
            superlatives += 1

    if not sentences:
        return 0.0, {
            "unsupported_claim_sentences": 0,
            "time_sensitive_sentences": 0,
            "superlative_sentences": 0,
        }

    density = unsupported_claims / len(sentences)
    score = density * 75 + (time_sensitive / len(sentences)) * 20 + (superlatives / len(sentences)) * 15
    if risky:
        score += statistics.mean(risky) * 0.2

    metrics = {
        "unsupported_claim_sentences": unsupported_claims,
        "time_sensitive_sentences": time_sensitive,
        "superlative_sentences": superlatives,
    }
    return clamp(score), metrics


def segment_windows(sentences: List[str], window: int = 7, stride: int = 3) -> List[tuple[int, int, List[str]]]:
    if not sentences:
        return []
    if len(sentences) <= window:
        return [(1, len(sentences), sentences)]

    windows = []
    for start in range(0, len(sentences) - window + 1, stride):
        end = start + window
        windows.append((start + 1, end, sentences[start:end]))
    if windows[-1][1] < len(sentences):
        windows.append((len(sentences) - window + 1, len(sentences), sentences[-window:]))
    return windows


def analyze_segments(sentences: List[str]) -> tuple[float, List[SegmentFinding]]:
    findings: List[SegmentFinding] = []
    scores: List[float] = []

    for start, end, chunk in segment_windows(sentences):
        joined = " ".join(chunk)
        tokens = tokenize(joined)
        ai_score, ai_metrics = overall_ai_style(chunk, tokens, joined.lower())
        hall_score, hall_metrics = overall_hallucination(chunk)
        reasons: List[str] = []

        if ai_metrics.get("repeated_starts_ratio", 0) >= 0.25:
            reasons.append("repeated sentence openings across an overlapping prose segment")
        if ai_metrics.get("lexical_diversity", 1) < 0.43:
            reasons.append("low lexical diversity across segment")
        if ai_metrics.get("technical_jargon_tokens", 0) / max(len(tokens), 1) > 0.07:
            reasons.append("dense technical vocabulary across segment")
        if hall_metrics.get("unsupported_claim_sentences", 0):
            reasons.append("one or more unsupported factual-looking claims in segment")
        if ai_metrics.get("transition_hits", 0) >= 2:
            reasons.append("clustered academic transitions")

        combined = clamp(ai_score * 0.75 + hall_score * 0.25)
        if combined >= 18 or hall_score >= 18:
            findings.append(
                SegmentFinding(
                    start_sentence=start,
                    end_sentence=end,
                    ai_style_score=round(ai_score, 1),
                    hallucination_score=round(hall_score, 1),
                    reasons=reasons or ["segment contributes to document-level risk"],
                    excerpt=normalize_whitespace(joined)[:420],
                )
            )
            scores.append(combined)

    findings.sort(
        key=lambda item: (item.ai_style_score * 0.75 + item.hallucination_score * 0.25),
        reverse=True,
    )
    risk = round(statistics.mean(scores), 1) if scores else 0.0
    return risk, findings[:8]


def extract_citation_findings(raw_text: str) -> tuple[float, List[CitationFinding]]:
    findings: List[CitationFinding] = []
    prose_line = re.compile(r"[A-Za-z].*[.!?]")

    for line_number, raw_line in enumerate(raw_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("%") or line.startswith("\\"):
            continue
        if not prose_line.search(line):
            continue

        if "&" in line and "\\hline" in line:
            continue

        citation_keys = re.findall(r"\\cite(?:t|p|alp|year|author)?\*?\{([^}]+)\}", line)
        keys = []
        for group in citation_keys:
            keys.extend(key.strip() for key in group.split(",") if key.strip())

        stripped = re.sub(r"\\cite(?:t|p|alp|year|author)?\*?\{[^}]+\}", " [CITATION] ", line)
        stripped = re.sub(r"\\(?:ref|pageref|autoref)\{[^}]+\}", " [REF] ", stripped)
        plain = strip_latex(stripped)
        sentences = split_sentences(plain)
        if not sentences:
            continue

        for sentence in sentences:
            lowered = sentence.lower()
            claim_score, claim_reasons = sentence_hallucination(sentence)
            claim_markers = count_phrase_hits(lowered, UNSUPPORTED_CLAIM_MARKERS)
            numeric_or_date = bool(re.search(r"\b(19|20)\d{2}\b|\b\d+(?:\.\d+)?%?\b", sentence))
            reasons: List[str] = []
            risk = 0.0

            if keys and (claim_markers or numeric_or_date):
                risk += 18.0
                reasons.append("verify that cited source directly supports this claim")
            if keys and len(keys) >= 3:
                risk += 8.0
                reasons.append("multiple citations attached to one sentence may hide weak source alignment")
            if not keys and claim_score >= 18:
                risk += claim_score
                reasons.extend(reason for reason in claim_reasons if "lowers" not in reason)
            if not keys and (claim_markers or numeric_or_date):
                risk += 10.0
                reasons.append("claim marker/date/number appears without visible citation")

            if risk >= 18:
                findings.append(
                    CitationFinding(
                        line=line_number,
                        citation_keys=keys,
                        risk=round(clamp(risk), 1),
                        reasons=list(dict.fromkeys(reasons)),
                        excerpt=normalize_whitespace(line)[:320],
                    )
                )

    findings.sort(key=lambda item: item.risk, reverse=True)
    if not findings:
        return 0.0, []
    return round(statistics.mean(item.risk for item in findings), 1), findings[:12]


def analyze_bypasser_artifacts(raw_text: str) -> tuple[float, List[BypasserFinding]]:
    findings = []
    for line_number, line in enumerate(raw_text.splitlines(), start=1):
        finding = line_bypasser_artifact(line, line_number)
        if finding:
            findings.append(finding)

    findings.sort(key=lambda item: item.score, reverse=True)
    if not findings:
        return 0.0, []
    return round(statistics.mean(item.score for item in findings), 1), findings[:10]


def revision_guidance_for_finding(finding: SentenceFinding) -> str:
    reasons = finding.ai_style_reasons + finding.hallucination_reasons
    sentence = finding.sentence

    if any("without visible support" in reason or "strong assertion" in reason for reason in reasons):
        return f"Verify or soften: {sentence}"
    if any("technical jargon" in reason or "mechanical precision" in reason for reason in reasons):
        return f"Split and anchor in concrete implementation evidence: {sentence}"
    if any("transition" in reason or "scaffolding" in reason for reason in reasons):
        return f"Remove generic transition and connect the idea directly to the previous sentence: {sentence}"
    if any("long" in reason for reason in reasons):
        return f"Break into two shorter sentences and keep one claim per sentence: {sentence}"
    return f"Review for author voice and source alignment: {sentence}"


def audit_text_deep(text: str, path: str) -> DeepAuditReport:
    base = audit_text(text, path)
    cleaned_text = strip_pdf_artifacts(text)
    processed = strip_latex(cleaned_text) if path.lower().endswith(".tex") else normalize_whitespace(cleaned_text)
    sentences = split_sentences(processed)

    segment_risk, risky_segments = analyze_segments(sentences)
    bypasser_risk, bypasser_artifacts = analyze_bypasser_artifacts(text)
    citation_risk, citation_findings = extract_citation_findings(text)

    high_impact = sorted(
        base.flagged_sentences,
        key=lambda item: (item.ai_style_score * 0.65 + item.hallucination_score * 0.35),
        reverse=True,
    )[:8]
    guidance = [revision_guidance_for_finding(finding) for finding in high_impact[:6]]

    return DeepAuditReport(
        base=base,
        segment_risk=segment_risk,
        bypasser_artifact_risk=bypasser_risk,
        citation_alignment_risk=citation_risk,
        high_impact_sentences=high_impact,
        risky_segments=risky_segments,
        bypasser_artifacts=bypasser_artifacts,
        citation_findings=citation_findings,
        revision_guidance=guidance,
    )


def confidence_level(word_count: int, sentence_count: int) -> str:
    if word_count >= 700 and sentence_count >= 12:
        return "medium"
    if word_count >= 180 and sentence_count >= 4:
        return "low"
    return "very low"


def audit_text(text: str, path: str) -> AuditReport:
    cleaned_text = strip_pdf_artifacts(text)
    processed = strip_latex(cleaned_text) if path.lower().endswith(".tex") else normalize_whitespace(cleaned_text)
    sentences = split_sentences(processed)
    tokens = tokenize(processed)

    ai_style_score, ai_metrics = overall_ai_style(sentences, tokens, processed.lower())
    hallucination_score, halluc_metrics = overall_hallucination(sentences)

    flagged: List[SentenceFinding] = []
    for sentence in sentences:
        ai_score, ai_reasons = sentence_ai_style(sentence)
        hall_score, hall_reasons = sentence_hallucination(sentence)
        if ai_score >= 12 or hall_score >= 18:
            flagged.append(
                SentenceFinding(
                    sentence=sentence,
                    ai_style_score=round(ai_score, 1),
                    hallucination_score=round(hall_score, 1),
                    ai_style_reasons=ai_reasons,
                    hallucination_reasons=hall_reasons,
                )
            )

    flagged.sort(
        key=lambda item: (item.ai_style_score + item.hallucination_score),
        reverse=True,
    )

    notes = [
        "This tool is a heuristic auditor, not a commercial authorship detector.",
        "High AI-style risk means the prose may sound templated, not that it was certainly AI-written.",
        "High hallucination risk means claims may need sourcing, dates, citations, or verification.",
    ]

    metrics = {
        **ai_metrics,
        **halluc_metrics,
    }

    return AuditReport(
        path=path,
        sentence_count=len(sentences),
        word_count=len(tokens),
        ai_style_risk=round(ai_style_score, 1),
        hallucination_risk=round(hallucination_score, 1),
        confidence=confidence_level(len(tokens), len(sentences)),
        notes=notes,
        metrics=metrics,
        flagged_sentences=flagged[:12],
    )


def report_to_text(report: AuditReport) -> str:
    lines = []
    lines.append(f"Path: {report.path}")
    lines.append(f"Sentences: {report.sentence_count}")
    lines.append(f"Words: {report.word_count}")
    lines.append(f"AI-style risk: {report.ai_style_risk}/100")
    lines.append(f"Hallucination risk: {report.hallucination_risk}/100")
    lines.append(f"Confidence: {report.confidence}")
    lines.append("")
    lines.append("Key metrics:")
    for key, value in report.metrics.items():
        lines.append(f"  - {key}: {value}")
    lines.append("")
    lines.append("Notes:")
    for note in report.notes:
        lines.append(f"  - {note}")
    lines.append("")
    if report.flagged_sentences:
        lines.append("Flagged sentences:")
        for idx, finding in enumerate(report.flagged_sentences, start=1):
            lines.append(
                f"  {idx}. AI-style {finding.ai_style_score}/100 | "
                f"Hallucination {finding.hallucination_score}/100"
            )
            lines.append(f"     Sentence: {finding.sentence}")
            if finding.ai_style_reasons:
                lines.append(f"     AI-style reasons: {', '.join(finding.ai_style_reasons)}")
            if finding.hallucination_reasons:
                lines.append(
                    "     Hallucination reasons: "
                    + ", ".join(finding.hallucination_reasons)
                )
    else:
        lines.append("Flagged sentences: none")
    return "\n".join(lines)


def deep_report_to_text(report: DeepAuditReport) -> str:
    lines = [report_to_text(report.base)]
    lines.append("")
    lines.append("Deep audit:")
    lines.append(f"  - Segment risk: {report.segment_risk}/100")
    lines.append(f"  - Bypasser/paraphrase artifact risk: {report.bypasser_artifact_risk}/100")
    lines.append(f"  - Citation alignment risk: {report.citation_alignment_risk}/100")
    lines.append("")
    lines.append("Deep-audit notes:")
    lines.append("  - Segment risk uses overlapping 5-10 sentence style windows, similar to public descriptions of commercial detectors.")
    lines.append("  - Bypasser artifact risk looks for suspicious formatting, homoglyph/control characters, and generic humanizer-style wording.")
    lines.append("  - Citation alignment risk is a triage list: it cannot verify sources by itself, but it tells you what to check first.")
    lines.append("")

    if report.risky_segments:
        lines.append("Risky overlapping segments:")
        for idx, segment in enumerate(report.risky_segments, start=1):
            lines.append(
                f"  {idx}. sentences {segment.start_sentence}-{segment.end_sentence} | "
                f"AI-style {segment.ai_style_score}/100 | Hallucination {segment.hallucination_score}/100"
            )
            lines.append(f"     Reasons: {', '.join(segment.reasons)}")
            lines.append(f"     Excerpt: {segment.excerpt}")
    else:
        lines.append("Risky overlapping segments: none")
    lines.append("")

    if report.bypasser_artifacts:
        lines.append("Bypasser/paraphrase artifacts:")
        for idx, artifact in enumerate(report.bypasser_artifacts, start=1):
            lines.append(f"  {idx}. line {artifact.line} | Risk {artifact.score}/100")
            lines.append(f"     Reasons: {', '.join(artifact.reasons)}")
            lines.append(f"     Excerpt: {artifact.excerpt}")
    else:
        lines.append("Bypasser/paraphrase artifacts: none")
    lines.append("")

    if report.citation_findings:
        lines.append("Citation and source-alignment checks:")
        for idx, finding in enumerate(report.citation_findings, start=1):
            keys = ", ".join(finding.citation_keys) if finding.citation_keys else "none"
            lines.append(f"  {idx}. line {finding.line} | Risk {finding.risk}/100 | citations: {keys}")
            lines.append(f"     Reasons: {', '.join(finding.reasons)}")
            lines.append(f"     Excerpt: {finding.excerpt}")
    else:
        lines.append("Citation and source-alignment checks: none")
    lines.append("")

    if report.revision_guidance:
        lines.append("Revision guidance:")
        for idx, guidance in enumerate(report.revision_guidance, start=1):
            lines.append(f"  {idx}. {guidance}")
    else:
        lines.append("Revision guidance: none")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit text for AI-style and hallucination-risk cues.")
    parser.add_argument("path", nargs="?", help="Path to a text or LaTeX file. Reads stdin if omitted.")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text output.")
    parser.add_argument("--deep", action="store_true", help="Add segment, bypasser-artifact, and citation-alignment checks.")
    parser.add_argument("--clean", action="store_true", help="Print cleaned prose for external scanners, then exit.")
    args = parser.parse_args()

    if args.path:
        file_path = pathlib.Path(args.path)
        text = file_path.read_text(encoding="utf-8")
        path = str(file_path)
    else:
        text = sys.stdin.read()
        path = "<stdin>"

    if args.clean:
        cleaned_text = strip_pdf_artifacts(text)
        if path.lower().endswith(".tex"):
            print(strip_latex(cleaned_text))
        else:
            print(normalize_whitespace(cleaned_text))
        return 0

    report = audit_text_deep(text, path) if args.deep else audit_text(text, path)

    if args.json:
        if args.deep:
            payload = asdict(report)
        else:
            payload = {
                **asdict(report),
                "flagged_sentences": [asdict(item) for item in report.flagged_sentences],
            }
        print(json.dumps(payload, indent=2))
    else:
        print(deep_report_to_text(report) if args.deep else report_to_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
