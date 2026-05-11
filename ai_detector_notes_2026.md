# AI Detection Research Notes (2026)

## What looks strongest right now

Commercial systems remain the most mature option if you need institution-facing reports, dashboards, or APIs:

- GPTZero: positioned as an AI detector with sentence-level highlighting and enterprise workflows.
- Originality.ai: positions itself around AI detection plus fact checking and plagiarism workflows.
- Copyleaks: markets AI detection plus API and enterprise compliance features.
- Turnitin: strongest education brand, especially for institutional workflows and reporting.

## What open-source gives you instead

Open-source repos are useful for research, benchmarking, and building internal heuristics, but they are not a plug-in replacement for Turnitin or GPTZero.

- GLTR: classic forensic-style interface for token-likelihood inspection.
- DetectGPT: paper-driven zero-shot detection approach based on probability curvature.
- Fast-DetectGPT: efficiency-focused improvement on DetectGPT-style ideas.
- RAID: benchmark dataset for evaluating robustness of machine-generated text detectors.

## Practical conclusion

If you need a "real detector" for university or client-facing proof, use a commercial service.

If you want local control, privacy, and custom behavior, build a risk auditor:

- AI-style risk:
  focuses on templated prose, repetitiveness, low stylistic variance, and generic scaffolding.
- Hallucination risk:
  focuses on factual-sounding claims, dates, percentages, superlatives, and weak visible support.

That is what `tools/text_risk_audit.py` does. It is intentionally framed as an auditor, not as a binary authorship judge.

## GPTZero-style cues now mirrored locally

The local auditor now also looks for several sentence-level signals similar to the explanations often shown by GPTZero:

- `robotic formality`:
  colon-led technical listing, especially when one sentence introduces a dense list of terms.
- `sophisticated clarity`:
  very polished technical phrasing that stays precise but can sound over-smoothed.
- `ornate verbs`:
  phrases such as `is designed to`, `allows the platform to`, or `makes it possible to`.
- `impersonal tone`:
  detached system-description language with little human anchoring.
- `technical jargon`:
  dense clusters of domain terms such as `schema`, `retrieval`, `validation`, or `orchestration`.
- `mechanical precision`:
  highly specific technical wording stacked in a compact sentence.
- `AI vocabulary`:
  stereotypical phrases such as `schema discovery`, `prompt construction`, or `hybrid retrieval`.

These are still heuristics, not authorship proof. They are meant to help rewrite detector-sensitive passages into more natural academic prose.

The auditor also now strips some repeated PDF-style header and footer artifacts before scoring, such as page numbers and repeated faculty/year headers. This helps when you paste text copied from a rendered PDF instead of from the source `.tex` file.

## Humanizing checklist for future rewrites

When revising report text after a detector scan, prefer this order:

1. Rewrite the sentences with the highest impact first.
2. Replace rigid `Label: explanation` bullets with short prose when the section allows it.
3. Reduce stacked technical phrases in one sentence; spread them across two simpler sentences.
4. Prefer plain verbs over ornate phrasing such as `is intended to`, `makes it possible to`, or `allows the platform to`.
5. Reduce impersonal system-description wording when a simpler subject can be used.
6. Keep academic structure, but simplify the sentence inside each section heading.
7. Re-run the local auditor after each pass and check the flagged reasons, not only the total score.

Goal:

- not to make the text casual;
- not to remove academic structure;
- but to reduce robotic formality, excessive jargon density, and template-like phrasing.

## Local academic humanizer

The repository now includes `tools/humanize_academic.py`, a conservative editing helper for `.tex` and plain-text files.

It is intentionally not a detector-bypass tool. Its purpose is to make academic prose clearer and more natural while preserving:

- citations such as `\cite{...}`;
- references and labels;
- inline formatting commands;
- equations, figures, tables, listings, and verbatim blocks;
- technical terms that belong to the report.

The script applies small, reviewable edits such as:

- replacing formulaic chapter openings;
- reducing inflated phrases like `is designed to` or `makes it possible to`;
- fixing compound modifiers such as `prompt-based` and `schema-based`;
- smoothing repeated transitions;
- simplifying nominalized phrasing without changing the claim.

Recommended workflow:

```powershell
# Preview suggested edits
uv run tools\humanize_academic.py chapters\chapter2.tex --diff

# Apply edits after reviewing the diff
uv run tools\humanize_academic.py chapters\chapter2.tex --write

# Re-audit the result
uv run tools\text_risk_audit.py chapters\chapter2.tex
```

On systems where `uv` cannot discover Python, run it with any Python 3.10+ interpreter:

```powershell
python tools\humanize_academic.py chapters\chapter2.tex --diff
```

Always read the generated diff before submission. A deterministic script can improve recurring style patterns, but it cannot decide whether a claim is true, whether a citation is the best support, or whether a sentence reflects the author's real intent.

## How to use the Python tool

If Python is installed:

```powershell
python tools\text_risk_audit.py chapters\chapter2.tex
python tools\text_risk_audit.py chapters\chapter3.tex
```

If you use `uv`:

```powershell
uv run tools\text_risk_audit.py chapters\chapter2.tex
uv run tools\text_risk_audit.py chapters\chapter3.tex
```

To scan pasted text instead of a file:

```powershell
Get-Content chapters\chapter2.tex | uv run tools\text_risk_audit.py
```

To get machine-readable output:

```powershell
uv run tools\text_risk_audit.py chapters\chapter2.tex --json
```

For a stronger GPTZero/Turnitin-inspired local audit:

```powershell
uv run tools\text_risk_audit.py chapters\chapter2.tex --deep
```

The deep mode adds:

- overlapping segment checks, similar in spirit to Turnitin-style long-form prose windows;
- sentence-impact ranking, similar in spirit to GPTZero-style highlighting;
- paraphraser/bypasser artifact checks for homoglyphs, zero-width characters, strange spacing, and generic humanizer-style substitutions;
- citation/source-alignment triage for factual claims, dates, numbers, superlatives, and strong assertions;
- revision guidance that says what to verify, soften, split, or anchor in evidence.

Deep mode still does not prove authorship. It is designed to answer: "Which passages should I revise or verify first?"

When comparing with GPTZero or similar tools, scan clean source text whenever possible. Text copied from the rendered PDF may contain word-break artifacts such as `com prising`, `f lows`, `dash board`, or `devel opment`. Deep mode now flags these artifacts and repairs common cases before local scoring, because broken PDF text can distort external detector results.

## How to read the result

The tool returns:

- `AI-style risk`:
  a heuristic score for templated phrasing, repetitive scaffolding, low stylistic variance, and overly smooth academic prose.
- `Hallucination risk`:
  a heuristic score for factual-sounding claims, dates, percentages, superlatives, or current-state wording that appear without visible support.
- `Confidence`:
  how much text was available for the estimate.
- `Key metrics`:
  supporting signals such as lexical diversity, repeated sentence openings, and phrase-template hits.
- `Flagged sentences`:
  the specific lines that most deserve revision.

Interpretation guide:

- `0-25`: low risk
- `26-50`: moderate risk
- `51-75`: high risk
- `76-100`: very high risk

These bands are only for editing guidance. They are not authorship proof.

## Current results on this report

After the last cleanup pass, the tool reported:

- `chapter2.tex`:
  `AI-style risk = 45.7/100`, `Hallucination risk = 29.8/100`
- `chapter3.tex`:
  `AI-style risk = 35.8/100`, `Hallucination risk = 27.6/100`

Practical meaning:

- Chapter 2 still has a few broad summary claims and technical overview sentences that can be tightened further.
- Chapter 3 improved a lot after reducing repeated Sprint 0 scaffolding and long list-introduction sentences.
- The remaining flagged items are mostly editing candidates, not proof of AI generation.

## Useful official links

- GPTZero: https://gptzero.me/
- Originality.ai: https://originality.ai/
- Originality.ai Fact Checker: https://help.originality.ai/en/article/fact-checker-dqwo21/
- Copyleaks: https://copyleaks.com/
- Turnitin Guides (AI writing reporting): https://guides.turnitin.com/hc/en-us/articles/40877428626317-AI-writing-statistics
- GLTR repo: https://github.com/HendrikStrobelt/detecting-fake-text
- Fast-DetectGPT repo: https://github.com/baoguangsheng/fast-detect-gpt
- RAID dataset: https://huggingface.co/datasets/liamdugan/raid
