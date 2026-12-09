# Final Evaluation Demo Checklist

## Before the evaluation

- [ ] Run `python -m unittest discover -s tests -v` and keep the actual result.
- [ ] Start with a clean copy of the project and confirm `run.bat` or the documented setup works.
- [ ] Set a local `SECRET_KEY`; use only the supplied synthetic demo records.
- [ ] Open the dashboard in a current browser and check laptop and mobile layouts.
- [ ] Confirm the report's student names and supervisor details; obtain the required supervisor signature separately.
- [ ] Verify the IEEE paper's full text before presenting any claims about its methods or findings; its DOI citation is in the report.

## Suggested 8–10 minute walkthrough

1. Sign in as `teacher@schoolflow.demo` / `demo123`; show dashboard values come from SQLite.
2. Create an event in a free venue/time slot and explain that submission creates two pending approval steps.
3. Attempt a conflicting time slot or venue over-capacity request and show the validation message.
4. Sign in as `hod.science@schoolflow.demo` / `demo123`; approve stage one with a comment and show the approval history.
5. Sign in as `principal@schoolflow.demo` / `demo123`; approve stage two and show the event becoming available.
6. Sign in as `student@schoolflow.demo` / `demo123`; register once and show that a duplicate active registration is rejected.
7. Return as the teacher; add an event task, submit a resource request and record an expense. Approve/return the resource as an authorized reviewer.
8. Upload a small `.txt` agenda and demonstrate the pending-review state, editing extracted text, and saving the human review. If Tesseract and `eng.traineddata` are installed, optionally upload a synthetic PNG or scanned PDF and compare OCR output with the source; otherwise skip live OCR and explain the documented optional setup.
9. Show analytics, student feedback (requires a student registration), CSV participant export, event report, ICS calendar and audit entries.
10. Explain that this local Flask prototype models a possible Power Platform design; no Microsoft tenant or production integration is connected.

## Demo account quick reference

| Role | Email |
|---|---|
| Administrator | `admin@schoolflow.demo` |
| Principal | `principal@schoolflow.demo` |
| Teacher | `teacher@schoolflow.demo` |
| Department Head — Cultural | `hod@schoolflow.demo` |
| Department Head — Science | `hod.science@schoolflow.demo` |
| Student | `student@schoolflow.demo` |

Use the passwords listed in the README. To prevent accidental state sharing, perform the demo against a disposable copy of the project database.

## Honest limitation statement

The prototype has an ordered two-stage approval workflow and local operational modules, but it does not implement every state in the proposed event lifecycle. It is not deployed with Power Apps, Power Automate, Dataverse, SharePoint, Entra ID, Outlook, Teams or Power BI. Do not claim production readiness, AI Builder accuracy or measured efficiency gains.

OCR setup and the 10-page scanned-PDF limit are documented in [OCR_SETUP.md](OCR_SETUP.md). Do not use real student or confidential documents for the OCR demonstration.
