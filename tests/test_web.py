import io

from app.web import app


def test_home_page_loads():
    client = app.test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b"Rapport Auditor" in response.data


def test_paste_audit_returns_metrics():
    client = app.test_client()

    response = client.post(
        "/audit",
        data={"text": "This chapter presents the platform. The system provides validation and orchestration."},
    )

    assert response.status_code == 200
    assert b"Words" in response.data
    assert b"Writing Signals" in response.data


def test_tex_upload_audit_works():
    client = app.test_client()
    payload = {
        "file": (
            io.BytesIO(b"\\section{Intro} This chapter presents the platform."),
            "chapter.tex",
        )
    }

    response = client.post("/audit", data=payload, content_type="multipart/form-data")

    assert response.status_code == 200
    assert b"chapter.tex" in response.data


def test_revision_preview_returns_diff():
    client = app.test_client()

    response = client.post("/revise", data={"text": "This chapter presents the platform."})

    assert response.status_code == 200
    assert b"Unified Diff" in response.data
    assert b"revision preview" in response.data


def test_empty_input_returns_friendly_error():
    client = app.test_client()

    response = client.post("/audit", data={"text": ""})

    assert response.status_code == 400
    assert b"Paste text or upload" in response.data
