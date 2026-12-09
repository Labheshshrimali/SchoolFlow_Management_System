# SchoolFlow — Project Design & Evaluation Guide

## Project identity

**Title:** Transforming School Organization Event Management With Microsoft Power Apps and Power Automate

**Prototype:** SchoolFlow — Smart School Event Management and Automation System

**Research reference:** A. C. Fidelino et al., “Transforming School Organization Event Management With Microsoft Power Apps and Power Automate,” 2024 9th International Conference on Information Technology and Digital Applications (ICITDA), 2024, pp. 1–8, doi: [10.1109/ICITDA64560.2024.10809439](https://doi.org/10.1109/ICITDA64560.2024.10809439).

SchoolFlow is a locally runnable engineering prototype that explores digitized event requests and automated approvals. The implementation uses Flask, SQLite, HTML, CSS and JavaScript. It is not a Power Apps application and does not provision Power Automate flows. DOI bibliographic metadata was verified for the supplied paper; consult the full IEEE paper before describing its specific methods or conclusions.

## Problem statement and objectives

School events commonly require communication among organizers, department leadership, principals, students and facility staff. Requests can become fragmented across messages and spreadsheets, and venue availability, expenses and participant data may be recorded separately. SchoolFlow models a shared event record and a sequential approval route to improve traceability in a demonstration setting.

Project objectives:

1. Capture structured event details, venue, schedule and planned budget.
2. Reject invalid dates, over-capacity requests and overlapping venue bookings.
3. Route event proposals through Department Head and Principal decisions in order.
4. Support event participation, coordination tasks and resource allocation.
5. Record expenses, supporting files, feedback, notifications and audit entries.
6. Produce basic analytics and CSV/ICS exports.
7. Map local prototype behaviors to a possible Microsoft Power Platform design.

## Architecture

```mermaid
flowchart LR
  User[Admin / Principal / Department Head / Teacher / Student]
  Browser[Responsive SchoolFlow UI]
  Routes[Flask API and role checks]
  Workflow[Event and approval logic]
  SQLite[(SQLite database)]
  Uploads[Local uploads directory]
  User --> Browser --> Routes --> Workflow
  Workflow --> SQLite
  Routes --> Uploads
```

### Technology

| Layer | Implementation |
|---|---|
| UI | HTML templates, vanilla JavaScript, responsive CSS |
| Application | Python 3 and Flask |
| Persistence | SQLite; tables created on application startup |
| Passwords | Werkzeug password hashes; legacy demo plaintext values are upgraded during initialization |
| Optional document parsing | `pypdf`, Pillow, pytesseract, a separately installed Tesseract executable, and English language data |
| External services | None required; no Microsoft tenant integration is included |

## Roles and authorization

| Role | Prototype permissions |
|---|---|
| Administrator | School-wide event visibility; can review the current approval stage; can add venues/resources; broad reports and audit access |
| Principal | School-wide event visibility; final approval only after Department Head approval; school-level reporting |
| Department Head | Department-scoped events; first-stage approvals for own department; resources and task monitoring |
| Teacher / Coordinator | Create events in own department; manage accessible event expenses, tasks, documents and resource requests |
| Student | View approved events; register/cancel; view own registrations; submit one feedback response per event |

The API is the security boundary. Hiding a navigation item is not treated as authorization. Department filtering is intentionally simple and based on the demo user's department string; a production institution should use directory-backed identities and explicit organizational relationships.

## Event and approval lifecycle

The database uses `Pending`, `Approved` and `Rejected` as event-level approval states. The two `approval_steps` rows express the current stage. Calendar/registration access is restricted to `Approved` events.

```mermaid
stateDiagram-v2
  [*] --> Pending: Coordinator submits
  Pending --> Pending: Department Head approves stage 1
  Pending --> Rejected: Department Head rejects
  Pending --> Approved: Principal approves stage 2
  Pending --> Rejected: Principal rejects
  Approved --> [*]: Registration / event operations
```

`POST /api/events/<id>/approve-step` and the retained compatibility endpoint `/api/events/<id>/decision` share the same ordered workflow logic. The active stage is selected server-side; the principal cannot act before the Department Head stage. Requests include comments, and the decision stores reviewer and timestamp. Normal event creation inserts both workflow steps. Existing pending rows are backfilled during database initialization.

The prototype does not yet implement a complete Draft → Submitted → Returned for Modification → Published → Ongoing → Completed resubmission state machine. Do not claim those states are implemented.

## Data model

| Table | Purpose / representative fields |
|---|---|
| `users` | Demo identity, email, password hash, role and department |
| `venues` | Name, capacity, location, availability, facilities and description |
| `events` | Organizer, department, schedule, venue, category, expected/actual attendance, objectives, budget and status |
| `approval_steps` | Event, ordered stage, reviewer role, decision, comments and decision timestamp |
| `registrations` | Unique event/student pair, registration state and timestamp |
| `expenses` | Event, item, category, amount, notes and recorded status |
| `resources` | Inventory name, quantity and notes |
| `event_resource_requests` | Requested quantity and Requested/Approved/Rejected/Returned status |
| `event_tasks` | Event, title, description, assignee, due date, priority and status |
| `event_documents` | Safe stored filename, uploader, event, extracted text/type and human-review status/metadata |
| `event_feedback` | One rating/comment per student/event |
| `notifications` | Per-user in-app message and read flag |
| `audit` | Actor, action, detail and timestamp |

SQLite tables are initialized on startup, and additive column migrations preserve existing local databases. Demo data is inserted only when the user table is empty.

## API overview

All API paths except health and sign-in require a session unless noted.

| Area | Routes |
|---|---|
| Session | `POST /api/login`, `POST /api/logout` |
| Dashboard | `GET /api/data`, `GET /api/health` (public health check) |
| Events | `POST /api/events`, `GET /api/approvals/<id>` |
| Approval | `POST /api/events/<id>/approve-step`, legacy `POST /api/events/<id>/decision` |
| Registration | `POST` / `DELETE /api/events/<id>/register`; `GET /api/events/<id>/registrations`; `PATCH /api/registrations/<id>` |
| Exports | `GET /api/events/<id>/registrations.csv`, `GET /api/export`, `GET /api/calendar.ics` |
| Venues/resources | `GET /api/venues`, `POST /api/venues` (Admin); `GET` / `POST /api/resources`; `POST /api/events/<id>/resource-request`; `PATCH /api/resource-requests/<id>` |
| Tasks/expenses | `GET` / `POST /api/tasks`, `PATCH /api/tasks/<id>`, `POST /api/expenses` |
| Documents | `POST` / `GET /api/events/<id>/documents`; `PATCH /api/events/<id>/documents/<document_id>/review` |
| Feedback/analytics | `POST` / `GET /api/events/<id>/feedback`, `GET /api/analytics` |
| Notifications | `POST /api/notifications/read` |

Validation errors return JSON with a useful `error` field. Common status codes are 400 for invalid input, 401 for missing authentication, 403 for role/scope violations, 404 for inaccessible records and 409 for conflicting or repeated actions.

## Workflow mapping to Microsoft Power Platform

| Prototype | Possible Microsoft design |
|---|---|
| Flask role-aware screens | Power Apps Canvas app with Entra ID |
| SQLite tables | Dataverse tables or SharePoint lists (choose with tenant owner) |
| Ordered approval steps | Power Automate sequential approvals |
| In-app messages | Power Automate notifications through Outlook or Teams |
| Local expense and event metrics | Power BI or Power Apps charts |
| Local document extraction | Optional AI Builder document processing, with human verification |
| Audit records | Dataverse auditing and governed retention |

The tenant blueprint in `power-platform-design/BLUEPRINT.md` is a proposal only. It is not an importable solution, flow package or Dataverse export.

## Validation and tests

Automated API tests use Python's built-in `unittest` and a temporary SQLite database:

```powershell
python -m unittest discover -s tests -v
```

The tests cover login, health, event validation, venue conflicts, sequential approval and legacy-route safety, event visibility, registration/feedback, expense validation, tasks, resource inventory, CSV/ICS, document text review, and optional real image/scanned-PDF OCR. The OCR integration test skips when Tesseract or English traineddata is unavailable. Re-run the suite after changes; a test result should only be reported after execution.

## Security, limitations and future scope

- Demo data only. Password hashing and API checks are implemented, but demo credentials are public and are unsuitable for deployment.
- Configure a strong `SECRET_KEY`; run only on a trusted local machine for evaluation. The built-in server is for development.
- No CSRF token implementation, MFA, rate limiting, production identity provider, HTTPS configuration, managed backups or comprehensive security review.
- Uploads are stored on local disk. The 10 MB request limit and extension allowlist are not a substitute for malware scanning, content-type validation or hardened object storage. Tesseract OCR is optional; OCR output is a draft and must be checked by a human.
- Department scoping, approval assignments and admin override are prototype policy choices, not a school's approved governance model.
- Resource availability is date-based and event resource request editing is limited; venue/resource CRUD is not a complete administrative inventory system.
- Expense records are tracked, but receipt attachment and expense approval workflow are not implemented.
- Event edits, archiving, delete controls, full lifecycle transitions, per-event access grants and live email/Teams reminders are not implemented.
- No actual Power Apps/Power Automate/Dataverse/SharePoint/Entra ID integration is present.
- No user study or measured efficiency/accuracy result is included. Do not claim outcome improvements unless independently measured.

Future work: obtain supervisor requirements; design a tenant data model and threat model; add signed-in identity integration; implement event editing and resubmission with versioned approvals; add receipt storage and expense review; add test coverage for concurrency and all access paths; and conduct a usability evaluation with consent and documented methodology.
