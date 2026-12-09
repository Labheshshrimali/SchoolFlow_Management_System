import os
import shutil
import sys
import subprocess
import tempfile
import unittest
from datetime import date, timedelta

BOOTSTRAP = tempfile.TemporaryDirectory()
os.environ['SCHOOLFLOW_DB'] = os.path.join(BOOTSTRAP.name, 'bootstrap.sqlite')
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

import app as schoolflow


class SchoolFlowApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        schoolflow.DB = os.path.join(self.temp_dir.name, 'schoolflow.sqlite')
        schoolflow.BASE = self.temp_dir.name
        schoolflow.app.config.update(TESTING=True, SECRET_KEY='test-secret')
        schoolflow.init_db()
        schoolflow.init_advanced_db()
        self.client = schoolflow.app.test_client()

    def tearDown(self):
        schoolflow.BASE = PROJECT_ROOT
        self.temp_dir.cleanup()

    def login(self, email, password='demo123'):
        response = self.client.post('/api/login', json={'email': email, 'password': password})
        self.assertEqual(response.status_code, 200, response.get_json())

    def create_event(self, title='Test engineering showcase', venue_id=4, day=None):
        event_day = day or (date.today() + timedelta(days=90)).isoformat()
        response = self.client.post('/api/events', json={
            'title': title,
            'category': 'Academic',
            'venue_id': venue_id,
            'event_date': event_day,
            'start_time': '10:00',
            'end_time': '12:00',
            'attendees': 40,
            'budget': 12000,
            'description': 'A test event',
            'objectives': 'Share student projects'
        })
        return response

    def test_login_password_hash_and_health(self):
        health = self.client.get('/api/health')
        self.assertEqual(health.status_code, 200)
        self.login('admin@schoolflow.demo', 'admin123')
        self.assertEqual(self.client.get('/api/data').status_code, 200)
        dashboard = self.client.get('/')
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b'view-resources', dashboard.data)

    def test_venue_capacity_date_and_role_validation(self):
        self.login('student@schoolflow.demo')
        self.assertEqual(self.create_event().status_code, 403)

        self.client.post('/api/logout')
        self.login('teacher@schoolflow.demo')
        too_large = self.create_event(title='Too many attendees', venue_id=4)
        payload = too_large.get_json()
        self.assertEqual(too_large.status_code, 200)
        self.assertTrue(payload['ok'])

        invalid = self.client.post('/api/events', json={
            'title': 'Over capacity', 'category': 'Academic', 'venue_id': 4,
            'event_date': (date.today() + timedelta(days=91)).isoformat(),
            'start_time': '10:00', 'end_time': '12:00', 'attendees': 61, 'budget': 100
        })
        self.assertEqual(invalid.status_code, 400)
        past = self.client.post('/api/events', json={
            'title': 'Past date', 'category': 'Academic', 'venue_id': 4,
            'event_date': (date.today() - timedelta(days=1)).isoformat(),
            'start_time': '10:00', 'end_time': '12:00', 'attendees': 10, 'budget': 100
        })
        self.assertEqual(past.status_code, 400)
        non_finite_budget = self.client.post('/api/events', json={
            'title': 'Invalid budget', 'category': 'Academic', 'venue_id': 4,
            'event_date': (date.today() + timedelta(days=92)).isoformat(),
            'start_time': '10:00', 'end_time': '12:00', 'attendees': 10, 'budget': 'nan'
        })
        self.assertEqual(non_finite_budget.status_code, 400)

    def test_venue_conflict_and_two_stage_approval_cannot_be_bypassed(self):
        self.login('teacher@schoolflow.demo')
        created = self.create_event()
        self.assertEqual(created.status_code, 200, created.get_json())
        event_id = created.get_json()['id']
        conflict = self.create_event(title='Overlapping engineering showcase')
        self.assertEqual(conflict.status_code, 409)

        self.client.post('/api/logout')
        self.login('principal@schoolflow.demo')
        legacy_decision = self.client.post(f'/api/events/{event_id}/decision', json={'status': 'Approved'})
        self.assertEqual(legacy_decision.status_code, 403)
        early_decision = self.client.post(f'/api/events/{event_id}/approve-step', json={'status': 'Approved'})
        self.assertEqual(early_decision.status_code, 403)

        self.client.post('/api/logout')
        self.login('hod.science@schoolflow.demo')
        first_stage = self.client.post(f'/api/events/{event_id}/approve-step',
                                       json={'status': 'Approved', 'comments': 'Department reviewed'})
        self.assertEqual(first_stage.status_code, 200, first_stage.get_json())
        self.assertEqual(first_stage.get_json()['event_status'], 'Pending')
        self.assertEqual(self.client.get(f'/api/approvals/{event_id}').get_json()[0]['status'], 'Approved')
        self.assertEqual(self.client.post(f'/api/events/{event_id}/approve-step',
                                          json={'status': 'Approved'}).status_code, 403)

        self.client.post('/api/logout')
        self.login('principal@schoolflow.demo')
        final_stage = self.client.post(f'/api/events/{event_id}/approve-step',
                                       json={'status': 'Approved', 'comments': 'Approved for publication'})
        self.assertEqual(final_stage.status_code, 200, final_stage.get_json())
        self.assertEqual(final_stage.get_json()['event_status'], 'Approved')

    def test_student_registration_feedback_and_role_scoping(self):
        self.login('teacher@schoolflow.demo')
        created = self.create_event()
        event_id = created.get_json()['id']
        self.client.post('/api/logout')
        self.login('hod.science@schoolflow.demo')
        self.client.post(f'/api/events/{event_id}/approve-step', json={'status': 'Approved'})
        self.client.post('/api/logout')
        self.login('principal@schoolflow.demo')
        self.client.post(f'/api/events/{event_id}/approve-step', json={'status': 'Approved'})
        self.client.post('/api/logout')
        self.login('student@schoolflow.demo')

        self.assertEqual(self.client.post(f'/api/events/{event_id}/register', json={}).status_code, 200)
        duplicate = self.client.post(f'/api/events/{event_id}/register', json={})
        self.assertEqual(duplicate.status_code, 409)
        feedback = self.client.post(f'/api/events/{event_id}/feedback',
                                    json={'rating': 5, 'comments': 'Well organized'})
        self.assertEqual(feedback.status_code, 200, feedback.get_json())
        dashboard = self.client.get('/api/data').get_json()
        self.assertTrue(all(event['status'] == 'Approved' for event in dashboard['events']))
        self.assertEqual(dashboard['expenses'], [])
        self.assertTrue(all('budget' not in event for event in dashboard['events']))
        self.assertEqual(self.client.get(f'/api/events/{event_id}/feedback').status_code, 403)
        self.assertEqual(self.client.get('/api/resources').status_code, 403)
        self.assertEqual(self.client.get('/api/export').status_code, 403)

    def test_tasks_resources_and_expense_validation(self):
        self.login('teacher@schoolflow.demo')
        created = self.create_event()
        event_id = created.get_json()['id']
        invalid_expense = self.client.post('/api/expenses', json={
            'event_id': event_id, 'item': 'Bad amount', 'amount': 'not-a-number'
        })
        self.assertEqual(invalid_expense.status_code, 400)

        task = self.client.post('/api/tasks', json={
            'event_id': event_id, 'title': 'Prepare room', 'priority': 'High',
            'due_date': 'not-a-date'
        })
        self.assertEqual(task.status_code, 400)
        task = self.client.post('/api/tasks', json={
            'event_id': event_id, 'title': 'Prepare room', 'priority': 'High'
        })
        self.assertEqual(task.status_code, 200, task.get_json())

        resources = self.client.get('/api/resources').get_json()
        resource_id = next(item['id'] for item in resources if item['name'] == 'Projector')
        over_request = self.client.post(f'/api/events/{event_id}/resource-request',
                                        json={'resource_id': resource_id, 'quantity': 9})
        self.assertEqual(over_request.status_code, 409)
        good_request = self.client.post(f'/api/events/{event_id}/resource-request',
                                        json={'resource_id': resource_id, 'quantity': 2})
        self.assertEqual(good_request.status_code, 200, good_request.get_json())

    def test_calendar_csv_and_document_upload(self):
        self.login('teacher@schoolflow.demo')
        event = self.create_event()
        event_id = event.get_json()['id']
        csv_response = self.client.get('/api/export')
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn(b'title', csv_response.data)
        self.assertEqual(self.client.get('/api/calendar.ics').status_code, 200)

        upload = self.client.post(f'/api/events/{event_id}/documents', data={
            'file': (self.make_text_file(), 'agenda.txt')
        }, content_type='multipart/form-data')
        self.assertEqual(upload.status_code, 200, upload.get_json())
        self.assertIn('event agenda', upload.get_json()['extracted_text'])
        self.assertEqual(upload.get_json()['review_status'], 'Pending review')

        document_id = upload.get_json()['id']
        reviewed = self.client.patch(
            f'/api/events/{event_id}/documents/{document_id}/review',
            json={'extracted_text': 'Human-corrected event agenda.'})
        self.assertEqual(reviewed.status_code, 200, reviewed.get_json())
        self.assertEqual(reviewed.get_json()['review_status'], 'Reviewed')
        documents = self.client.get(f'/api/events/{event_id}/documents').get_json()
        self.assertEqual(documents[0]['extracted_text'], 'Human-corrected event agenda.')
        self.assertEqual(documents[0]['review_status'], 'Reviewed')
        self.assertEqual(documents[0]['reviewer_name'], 'Riya Patel')
        too_long = self.client.patch(
            f'/api/events/{event_id}/documents/{document_id}/review',
            json={'extracted_text': 'x' * (schoolflow.MAX_DOCUMENT_TEXT + 1)})
        self.assertEqual(too_long.status_code, 400)

    def test_image_and_scanned_pdf_ocr_with_tesseract(self):
        executable = os.environ.get('TESSERACT_CMD') or shutil.which('tesseract')
        if not executable:
            for candidate in (
                r'C:\Program Files\Tesseract-OCR\tesseract.exe',
                r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
            ):
                if os.path.isfile(candidate):
                    executable = candidate
                    break
        if not executable:
            self.skipTest('Tesseract executable is not installed')
        try:
            languages = subprocess.run(
                [executable, '--list-langs'], capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired) as error:
            self.skipTest(f'Tesseract could not be queried: {error}')
        if languages.returncode != 0 or '\neng\n' not in f'\n{languages.stdout}\n':
            self.skipTest('Tesseract English traineddata (eng) is not installed')

        from io import BytesIO
        from PIL import Image, ImageDraw, ImageFont

        image = Image.new('RGB', (1600, 320), 'white')
        draw = ImageDraw.Draw(image)
        font_path = r'C:\Windows\Fonts\arial.ttf'
        selected_font = ImageFont.truetype(font_path, 82) if os.path.isfile(font_path) else ImageFont.load_default()
        draw.text((55, 85), 'SCHOOLFLOW AGENDA', fill='black', font=selected_font)

        image_stream = BytesIO()
        image.save(image_stream, format='PNG')
        image_stream.seek(0)
        pdf_stream = BytesIO()
        image.save(pdf_stream, format='PDF')
        pdf_stream.seek(0)

        self.login('teacher@schoolflow.demo')
        event = self.create_event()
        event_id = event.get_json()['id']
        image_upload = self.client.post(f'/api/events/{event_id}/documents', data={
            'file': (image_stream, 'agenda.png')
        }, content_type='multipart/form-data')
        self.assertEqual(image_upload.status_code, 200, image_upload.get_json())
        self.assertEqual(image_upload.get_json()['document_type'], 'Image / OCR')
        self.assertEqual(image_upload.get_json()['review_status'], 'Pending review')
        self.assertIn('schoolflow', image_upload.get_json()['extracted_text'].lower())

        pdf_upload = self.client.post(f'/api/events/{event_id}/documents', data={
            'file': (pdf_stream, 'scanned-agenda.pdf')
        }, content_type='multipart/form-data')
        self.assertEqual(pdf_upload.status_code, 200, pdf_upload.get_json())
        self.assertEqual(pdf_upload.get_json()['document_type'], 'Scanned PDF / OCR')
        self.assertEqual(pdf_upload.get_json()['review_status'], 'Pending review')
        self.assertIn('schoolflow', pdf_upload.get_json()['extracted_text'].lower())

    def test_student_cannot_review_event_documents(self):
        self.login('teacher@schoolflow.demo')
        event = self.create_event()
        event_id = event.get_json()['id']
        upload = self.client.post(f'/api/events/{event_id}/documents', data={
            'file': (self.make_text_file(), 'agenda.txt')
        }, content_type='multipart/form-data')
        self.assertEqual(upload.status_code, 200, upload.get_json())
        document_id = upload.get_json()['id']

        self.client.post('/api/logout')
        self.login('student@schoolflow.demo')
        response = self.client.patch(
            f'/api/events/{event_id}/documents/{document_id}/review',
            json={'extracted_text': 'Unauthorised edit'})
        self.assertEqual(response.status_code, 403)

    @staticmethod
    def make_text_file():
        from io import BytesIO
        return BytesIO(b'This is the event agenda.')


if __name__ == '__main__':
    unittest.main()
