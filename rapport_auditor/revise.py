#!/usr/bin/env python3
"""
Conservative academic prose style reviser for LaTeX and plain text files.

The goal is to revise common over-polished academic patterns into clearer,
more natural prose while preserving citations, LaTeX commands, equations,
tables, figures, and technical terms. Use it as an editing assistant, then
read the diff like any other academic revision.
"""

from __future__ import annotations

import argparse
import difflib
import pathlib
import re
import sys
from dataclasses import dataclass
from typing import Callable, Iterable, List


SKIP_ENVIRONMENTS = {
    "equation",
    "equation*",
    "align",
    "align*",
    "figure",
    "figure*",
    "table",
    "table*",
    "tabular",
    "tikzpicture",
    "lstlisting",
    "verbatim",
}


@dataclass
class Edit:
    line: int
    before: str
    after: str
    reason: str


@dataclass(frozen=True)
class Rule:
    pattern: re.Pattern[str]
    replacement: str | Callable[[re.Match[str]], str]
    reason: str


def compile_rule(pattern: str, replacement: str | Callable[[re.Match[str]], str], reason: str) -> Rule:
    return Rule(re.compile(pattern, flags=re.IGNORECASE), replacement, reason)


RULES: List[Rule] = [
    compile_rule(
        r"\bThis chapter examines\b",
        "This chapter studies",
        "replace formulaic chapter opening",
    ),
    compile_rule(
        r"\bThis chapter presents\b",
        "This chapter describes",
        "replace formulaic chapter opening",
    ),
    compile_rule(
        r"\bFirst, we will outline\b",
        "It first outlines",
        "reduce conversational roadmap phrasing",
    ),
    compile_rule(
        r"\bThen, we will show\b",
        "It then explains",
        "reduce conversational roadmap phrasing",
    ),
    compile_rule(
        r"\bPractically speaking,\s*",
        "In practice, ",
        "use concise academic transition",
    ),
    compile_rule(
        r"\bAs a result,\s*",
        "Consequently, ",
        "vary repeated causal transition",
    ),
    compile_rule(
        r"\bDue to limitations on\b",
        "Because of limits on",
        "use plainer causal phrasing",
    ),
    compile_rule(
        r"\bthe process of schema sub-setting\b",
        "schema subsetting",
        "remove nominalized phrasing",
    ),
    compile_rule(
        r"\battempting to provide intelligence about\b",
        "built to analyze",
        "replace vague abstract phrasing",
    ),
    compile_rule(
        r"\bis mainly used to assist\b",
        "mainly helps",
        "replace passive support phrase",
    ),
    compile_rule(
        r"\bare mainly used to assist\b",
        "mainly help",
        "replace passive support phrase",
    ),
    compile_rule(
        r"\bdesigned to increase access to\b",
        "built to improve access to",
        "replace inflated design phrase",
    ),
    compile_rule(
        r"\bdecrease the time required to reach\b",
        "shorten the path to",
        "replace wordy outcome phrase",
    ),
    compile_rule(
        r"\bPerformance in terms of\b",
        "Performance measured by",
        "replace wordy metric phrase",
    ),
    compile_rule(
        r"\bhas increased dramatically,\s*however\s+production databases\b",
        "has increased dramatically; however, production databases",
        "repair contrast punctuation",
    ),
    compile_rule(
        r"\bproduction databases continue to present challenges to\b",
        "production databases still challenge",
        "replace impersonal abstract phrasing",
    ),
    compile_rule(
        r"\bcompany specific\b",
        "company-specific",
        "fix compound modifier",
    ),
    compile_rule(
        r"\bproduction level\b",
        "production-level",
        "fix compound modifier",
    ),
    compile_rule(
        r"\bprompt based\b",
        "prompt-based",
        "fix compound modifier",
    ),
    compile_rule(
        r"\bschema based\b",
        "schema-based",
        "fix compound modifier",
    ),
    compile_rule(
        r"\bgraph aware\b",
        "graph-aware",
        "fix compound modifier",
    ),
    compile_rule(
        r"\bvector based\b",
        "vector-based",
        "fix compound modifier",
    ),
    compile_rule(
        r"\bthe increasing prevalence of\b",
        "the growing use of",
        "replace inflated academic phrase",
    ),
    compile_rule(
        r"\bwhereas\b",
        "while",
        "prefer plainer contrast",
    ),
    compile_rule(
        r"\bvery beneficial\b",
        "useful",
        "replace vague intensifier",
    ),
    compile_rule(
        r"\bmake implicit assumptions in user intent explicit\b",
        "clarify implicit user intent",
        "tighten abstract phrase",
    ),
    compile_rule(
        r"\bcan greatly limit\b",
        "can reduce",
        "remove weak intensifier",
    ),
    compile_rule(
        r"\bRecent retrieval systems are increasingly avoiding relying upon\b",
        "Recent retrieval systems increasingly avoid relying on",
        "smooth awkward construction",
    ),
    compile_rule(
        r"\bRather they combine\b",
        "Instead, they combine",
        "repair transition punctuation",
    ),
    compile_rule(
        r"\bthe entire process easier to follow and verify\b",
        "the process easier to follow and verify",
        "remove unnecessary intensifier",
    ),
    compile_rule(
        r"\bsubsequently normalized\b",
        "then normalized",
        "prefer natural sequence marker",
    ),
    compile_rule(
        r"\bAdditional papers referenced\b",
        "The additional papers referenced",
        "make sentence opening more natural",
    ),
    compile_rule(
        r"\bultimately not utilized\b",
        "not used",
        "replace inflated wording",
    ),
    compile_rule(
        r"\bIt is therefore more accurate to describe\b",
        "A more precise description is",
        "replace template-like phrasing",
    ),
    compile_rule(
        r"\bThe main verified components are\b",
        "The verified components are",
        "remove boilerplate emphasis",
    ),
    compile_rule(
        r"\bIn practical terms,\s*",
        "In practice, ",
        "replace repeated practical transition",
    ),
    compile_rule(
        r"\bmakes it possible to\b",
        "allows",
        "replace ornate verb phrase",
    ),
    compile_rule(
        r"\bis intended to\b",
        "aims to",
        "replace detached design phrase",
    ),
    compile_rule(
        r"\bis designed to\b",
        "is built to",
        "replace detached design phrase",
    ),
    compile_rule(
        r"\ballows the platform to\b",
        "lets the platform",
        "replace ornate verb phrase",
    ),
    compile_rule(
        r"\bserves to\b",
        "helps",
        "replace wordy support phrase",
    ),
]


def is_latex_command_line(line: str) -> bool:
    stripped = line.lstrip()
    if not stripped.startswith("\\"):
        return False
    return bool(re.match(r"^\\(?:section|subsection|subsubsection|chapter|caption|label|cite|ref|begin|end|item|includegraphics|centering|hline)\b", stripped))


def update_environment_stack(line: str, stack: list[str]) -> None:
    for env in re.findall(r"\\begin\{([^}]+)\}", line):
        stack.append(env)
    for env in re.findall(r"\\end\{([^}]+)\}", line):
        if env in stack:
            stack.reverse()
            stack.remove(env)
            stack.reverse()


def in_skipped_environment(stack: Iterable[str]) -> bool:
    return any(env in SKIP_ENVIRONMENTS for env in stack)


def protect_inline_latex(line: str) -> tuple[str, dict[str, str]]:
    protected: dict[str, str] = {}

    patterns = [
        r"\$[^$]*\$",
        r"\\\[[\s\S]*?\\\]",
        r"\\\([\s\S]*?\\\)",
        r"\\(?:cite|ref|label|textbf|textit|emph|texttt|url|href)\*?(?:\[[^\]]*\])?\{[^{}]*\}(?:\{[^{}]*\})?",
    ]

    def store(match: re.Match[str]) -> str:
        key = f"@@LATEX{len(protected)}@@"
        protected[key] = match.group(0)
        return key

    protected_line = line
    for pattern in patterns:
        protected_line = re.sub(pattern, store, protected_line)
    return protected_line, protected


def restore_inline_latex(line: str, protected: dict[str, str]) -> str:
    for key, value in protected.items():
        line = line.replace(key, value)
    return line


def apply_rules_to_line(line: str) -> tuple[str, list[str]]:
    protected_line, protected = protect_inline_latex(line)
    reasons: list[str] = []
    updated = protected_line

    for rule in RULES:
        new_value, count = rule.pattern.subn(rule.replacement, updated)
        if count:
            reasons.append(rule.reason)
            updated = new_value

    updated = re.sub(r"\s+([,.;:])", r"\1", updated)
    updated = re.sub(r" {2,}", " ", updated)
    return restore_inline_latex(updated, protected), reasons


def humanize_text(text: str) -> tuple[str, list[Edit]]:
    lines = text.splitlines(keepends=True)
    stack: list[str] = []
    edits: list[Edit] = []
    output: list[str] = []

    for index, line in enumerate(lines, start=1):
        before_stack = list(stack)
        skip = in_skipped_environment(before_stack) or is_latex_command_line(line)

        if skip or not line.strip() or line.lstrip().startswith("%"):
            output.append(line)
        else:
            newline = "\n" if line.endswith("\n") else ""
            body = line[:-1] if newline else line
            updated, reasons = apply_rules_to_line(body)
            if updated != body:
                edits.append(Edit(index, body, updated, "; ".join(dict.fromkeys(reasons))))
            output.append(updated + newline)

        update_environment_stack(line, stack)

    return "".join(output), edits


def revise_text(text: str) -> tuple[str, list[Edit]]:
    return humanize_text(text)


def format_report(path: str, edits: list[Edit], limit: int) -> str:
    lines = [f"Path: {path}", f"Edits: {len(edits)}"]
    if edits:
        lines.append("")
        lines.append("Changed lines:")
        for edit in edits[:limit]:
            lines.append(f"  - line {edit.line}: {edit.reason}")
            lines.append(f"    before: {edit.before.strip()}")
            lines.append(f"    after:  {edit.after.strip()}")
        if len(edits) > limit:
            lines.append(f"  ... {len(edits) - limit} more edits omitted")
    return "\n".join(lines)


def build_diff(path: pathlib.Path, before: str, after: str) -> str:
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=str(path),
            tofile=f"{path} (revision preview)",
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Conservatively revise academic prose while preserving LaTeX structure."
    )
    parser.add_argument("path", nargs="?", help="Text or .tex file. Reads stdin if omitted.")
    parser.add_argument("--write", action="store_true", help="Overwrite the input file with the revised text.")
    parser.add_argument("--diff", action="store_true", help="Print a unified diff.")
    parser.add_argument("--report-limit", type=int, default=20, help="Maximum changed lines to show in the report.")
    args = parser.parse_args()

    if args.path:
        path = pathlib.Path(args.path)
        before = path.read_text(encoding="utf-8")
        display_path = str(path)
    else:
        path = None
        before = sys.stdin.read()
        display_path = "<stdin>"

    after, edits = humanize_text(before)

    if args.diff:
        if path is None:
            sys.stdout.write("Diff output needs a file path.\n")
        else:
            sys.stdout.write(build_diff(path, before, after))
            if edits:
                sys.stdout.write("\n")

    print(format_report(display_path, edits, args.report_limit))

    if args.write:
        if path is None:
            sys.stderr.write("--write requires a file path.\n")
            return 2
        path.write_text(after, encoding="utf-8")
        print(f"\nWrote revised file: {path}")
    elif not args.diff and path is None:
        sys.stdout.write("\n--- revised text ---\n")
        sys.stdout.write(after)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
