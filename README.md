# Rapport Auditor

Rapport Auditor is a local web app for reviewing academic report drafts. It checks plain text and LaTeX for repetition, dense academic style, and factual claims that may need clearer citation support.

The app is designed for student reports and PFE-style writing. It is not a plagiarism checker, not a submission checker, and not a submission guarantee. Treat its output as an editing checklist.

## Privacy

Rapport Auditor runs on your machine. Uploaded `.tex` and `.txt` files are processed in memory and are not stored by the app.

## Install

```powershell
cd rapport-auditor
python -m pip install -r requirements.txt
```

## Run

```powershell
python -m flask --app app.web run --debug
```

Then open:

```text
http://127.0.0.1:5000
```

## Features

- Paste text or upload a UTF-8 `.tex` / `.txt` file.
- See word count, sentence count, writing-style risk, claim-support risk, and confidence.
- Review flagged sentences with concrete reasons.
- Find repeated sentence starts and repeated bigrams.
- Preview conservative style revisions as a diff without overwriting files.
- View cleaned text for external review workflows.

## Screenshot

Add a screenshot here after running the app locally.

## Academic Use

Use the app to improve clarity, repetition, and source visibility. Always review suggestions manually, preserve your meaning, and follow your institution's academic integrity rules.
