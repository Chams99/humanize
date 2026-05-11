from __future__ import annotations

import difflib
from dataclasses import asdict

from flask import Flask, render_template, request

from rapport_auditor.audit import audit_text_deep, strip_latex, strip_pdf_artifacts
from rapport_auditor.repetition import analyze_repetition
from rapport_auditor.revise import revise_text


ALLOWED_EXTENSIONS = {".tex", ".txt"}
MAX_INPUT_CHARS = 250_000

app = Flask(__name__)


PUBLIC_TEXT_REPLACEMENTS = {
    "AI-style": "template-style",
    "AI style": "template style",
    "AI-written": "machine-polished",
    "authorship detector": "submission checker",
    "commercial authorship detector": "commercial submission checker",
    "hallucination": "claim-support",
    "Hallucination": "Claim-support",
    "AI vocabulary": "template-like vocabulary",
}


def _public_text(value: str) -> str:
    output = value
    for old, new in PUBLIC_TEXT_REPLACEMENTS.items():
        output = output.replace(old, new)
    return output


def _public_findings(report):
    findings = []
    for finding in report.base.flagged_sentences:
        reasons = finding.ai_style_reasons + finding.hallucination_reasons
        findings.append(
            {
                "sentence": finding.sentence,
                "style_score": finding.ai_style_score,
                "support_score": finding.hallucination_score,
                "reasons": [_public_text(reason) for reason in reasons],
            }
        )
    return findings


def _read_input() -> tuple[str, str, str | None]:
    pasted = request.form.get("text", "")
    uploaded = request.files.get("file")

    if uploaded and uploaded.filename:
        filename = uploaded.filename
        suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if suffix not in ALLOWED_EXTENSIONS:
            return "", filename, "Please upload a .tex or .txt file."
        raw = uploaded.read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return "", filename, "Please use UTF-8 encoded text files."
        return text[:MAX_INPUT_CHARS], filename, None

    return pasted[:MAX_INPUT_CHARS], "pasted text", None


def _clean_text(text: str, source_name: str) -> str:
    cleaned = strip_pdf_artifacts(text)
    if source_name.lower().endswith(".tex"):
        return strip_latex(cleaned)
    return cleaned


def _revision_diff(source_name: str, before: str, after: str) -> str:
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=source_name,
            tofile=f"{source_name} (revision preview)",
        )
    )


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/audit")
def audit():
    text, source_name, error = _read_input()
    if error:
        return render_template("index.html", error=error, text=text), 400
    if not text.strip():
        return render_template("index.html", error="Paste text or upload a .tex/.txt file."), 400

    report = audit_text_deep(text, source_name)
    repetition = analyze_repetition(text)
    cleaned_text = _clean_text(text, source_name)
    public_notes = [_public_text(note) for note in report.base.notes + report.revision_guidance]

    return render_template(
        "index.html",
        mode="audit",
        text=text,
        source_name=source_name,
        report=report,
        report_dict=asdict(report),
        public_notes=public_notes,
        public_findings=_public_findings(report),
        repetition=repetition,
        cleaned_text=cleaned_text,
    )


@app.post("/revise")
def revise():
    text, source_name, error = _read_input()
    if error:
        return render_template("index.html", error=error, text=text), 400
    if not text.strip():
        return render_template("index.html", error="Paste text or upload a .tex/.txt file."), 400

    revised, edits = revise_text(text)
    diff = _revision_diff(source_name, text, revised)

    return render_template(
        "index.html",
        mode="revise",
        text=text,
        source_name=source_name,
        edits=edits,
        diff=diff,
        revised_text=revised,
    )


if __name__ == "__main__":
    app.run(debug=True)
