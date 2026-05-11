from rapport_auditor.audit import audit_text, strip_latex
from rapport_auditor.repetition import analyze_repetition
from rapport_auditor.revise import revise_text


def test_audit_plain_text_returns_metrics():
    text = (
        "This chapter presents the implemented platform. "
        "The system provides schema discovery, validation, orchestration, and hybrid retrieval. "
        "It achieved 95 percent accuracy in all cases without visible citation."
    )

    report = audit_text(text, "sample.txt")

    assert report.word_count > 0
    assert report.sentence_count >= 2
    assert isinstance(report.flagged_sentences, list)


def test_latex_is_stripped_for_analysis():
    text = r"\section{Intro} This chapter presents the platform. \textbf{Important result}."

    stripped = strip_latex(text)

    assert "\\section" not in stripped
    assert "Important result" in stripped


def test_repetition_accepts_arbitrary_text():
    text = (
        "The system works well in production today. "
        "The system responds quickly during tests. "
        "The system records data safely every time. "
        "Another sentence appears with enough words."
    )

    report = analyze_repetition(text)

    assert ("the system", 3) in report.repeated_starts


def test_revision_preview_preserves_inline_latex_and_does_not_require_file_write():
    text = r"This chapter presents the result with \textbf{important} notation."

    revised, edits = revise_text(text)

    assert r"\textbf{important}" in revised
    assert edits
    assert "This chapter describes" in revised
