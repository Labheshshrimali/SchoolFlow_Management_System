# SchoolFlow

SchoolFlow is a locally runnable school-event management prototype built with Flask and SQLite. It demonstrates role-aware event coordination, venue checks, sequential approvals, registrations, resources, tasks, expenses, document review, and basic reporting.

> **Scope:** SchoolFlow is an independent academic prototype. It is not a production school information system, and it is not a Microsoft Power Apps or Power Automate deployment. Its sample records and demo accounts are synthetic.

![SchoolFlow dashboard](docs/figures/schoolflow-dashboard.png)

## Features

- Role-aware sign-in and server-side authorization checks.
- Event requests with date, venue-capacity, and overlapping-booking validation.
- Sequential **Department Head → Principal** approvals with comments and recorded decisions.
- Student registrations, cancellations, attendance tracking, and roster export.
- Venue and shared-resource requests, event tasks, expenses, and budget summaries.
- Event document uploads, text extraction, optional OCR, and human review of extracted text.
- Feedback, notifications, audit entries, analytics, CSV exports, and an ICS calendar export.
- Automated API tests using Python's built-in `unittest` framework.

The application uses Flask, SQLite, Jinja templates, HTML, CSS, and JavaScript. No external service or Microsoft tenant is required to run the prototype.

## Requirements

- Python 3.10 or later.
- Internet access for the first dependency installation, unless the required packages are already available.
- Optional OCR: Tesseract OCR installed separately, with English (`eng`) language data. OCR output is only a draft and requires human review.

## Run locally

### Windows

The launcher creates a virtual environment and installs the dependencies if needed:

```bat
run.bat
```

Or install and run manually in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in a browser. The app initializes its local SQLite database and synthetic demo records on first run. For isolated tests, the test suite uses temporary databases.

## Demo accounts

These accounts are for local demonstration only. They are not suitable for deployment or real student information.

| Role | Email | Demo password |
|---|---|---|
| Administrator | `admin@schoolflow.demo` | `admin123` |
| Principal | `principal@schoolflow.demo` | `demo123` |
| Teacher / Coordinator | `teacher@schoolflow.demo` | `demo123` |
| Department Head — Cultural | `hod@schoolflow.demo` | `demo123` |
| Department Head — Science | `hod.science@schoolflow.demo` | `demo123` |
| Student | `student@schoolflow.demo` | `demo123` |

Do not reuse these credentials or place real student information in this prototype.

## Run the tests

```powershell
python -m unittest discover -s tests -v
```

The OCR integration test is conditional. It skips when Tesseract or its English language data is unavailable; the rest of the test suite does not require Tesseract.

## Project layout

```text
app.py                    Flask application and API
templates/                Jinja HTML pages
static/                   Browser JavaScript and CSS
tests/                    Automated API tests
docs/                     Project guide, setup notes, and diagrams
power-platform-design/    Proposed design blueprint only
requirements.txt          Python dependencies
run.bat                   Windows setup and launcher
run.sh                    Unix-like setup and launcher
```

## Documentation

- [Project guide](docs/PROJECT_GUIDE.md) — architecture, data model, API, workflow, testing, and limitations.
- [Project audit](docs/PROJECT_AUDIT.md) — implementation scope and known gaps.
- [OCR setup](docs/OCR_SETUP.md) — optional Tesseract setup and document-review behavior.
- [Demo checklist](docs/FINAL_DEMO_CHECKLIST.md) — local walkthrough.
- [Power Platform blueprint](power-platform-design/BLUEPRINT.md) — a future design proposal, not an exported or deployed Microsoft solution.

## Security and limitations

This is a development prototype, not a production-ready system. It uses public demo credentials and the Flask development server. Before any real deployment, the application would need institution-approved identity and access policies, a production hosting and database design, CSRF protection, rate limiting, security review, managed backups, and appropriate privacy and data-retention controls. Upload size and file-extension checks do not replace malware scanning or hardened document storage.

The application does not connect to Dataverse, SharePoint, Microsoft Entra ID, Power Automate, Outlook, Teams, or Power BI. It does not include a complete event lifecycle, production identity management, or a formal usability or performance evaluation. See the project guide for details.

## License

No license is currently specified. All rights remain with their respective owners; contact the project owner before reusing or distributing this code.
