from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_file
import sqlite3, os, csv, io, shutil
from datetime import datetime, date
from functools import wraps
import math
from werkzeug.security import check_password_hash, generate_password_hash

BASE=os.path.dirname(os.path.abspath(__file__))
DB=os.environ.get('SCHOOLFLOW_DB',os.path.join(BASE,'schoolflow.db'))
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY') or os.urandom(32)
app.config['MAX_CONTENT_LENGTH']=10*1024*1024
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax')

@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({'error':'File is larger than the 10 MB upload limit'}),413

ROLES=['Admin','Teacher','Principal','Department Head','Student']
def db():
    c=sqlite3.connect(DB,timeout=10)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c

def has_role(*roles):
    return session.get('role') in roles

def can_access_event(event, allow_student=False):
    role=session.get('role')
    if role in ('Admin','Principal'):
        return True
    if role=='Student':
        return allow_student and event['status']=='Approved'
    if role=='Department Head':
        return event['department']==session.get('department')
    if role=='Teacher':
        return event['organizer_id']==session.get('uid') or event['department']==session.get('department')
    return False

def event_for_user(c, eid, allow_student=False):
    event=c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
    if event and can_access_event(event,allow_student):
        return event
    return None

def positive_int(value, label, maximum=1000000):
    try:
        result=int(value)
    except (TypeError,ValueError):
        raise ValueError(f'{label} must be a whole number')
    if result<1 or result>maximum:
        raise ValueError(f'{label} must be between 1 and {maximum}')
    return result

def nonnegative_amount(value, label):
    try:
        result=float(value)
    except (TypeError,ValueError):
        raise ValueError(f'{label} must be a valid amount')
    if not math.isfinite(result) or result<0 or result>1000000000:
        raise ValueError(f'{label} must be between 0 and 1,000,000,000')
    return result

def migrate_columns(c, table, columns):
    existing={row['name'] for row in c.execute(f'PRAGMA table_info({table})')}
    for name, definition in columns.items():
        if name not in existing:
            c.execute(f'ALTER TABLE {table} ADD COLUMN {name} {definition}')

def init_db():
    c=db(); q=c.cursor()
    q.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password TEXT, role TEXT, department TEXT);
    CREATE TABLE IF NOT EXISTS venues(id INTEGER PRIMARY KEY, name TEXT UNIQUE, capacity INTEGER, location TEXT, available INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, title TEXT, description TEXT, category TEXT, organizer_id INTEGER, department TEXT, venue_id INTEGER, event_date TEXT, start_time TEXT, end_time TEXT, attendees INTEGER, budget REAL, status TEXT DEFAULT 'Pending', created_at TEXT, FOREIGN KEY(organizer_id) REFERENCES users(id), FOREIGN KEY(venue_id) REFERENCES venues(id));
    CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY, event_id INTEGER, item TEXT, amount REAL, notes TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS registrations(id INTEGER PRIMARY KEY, event_id INTEGER, student_id INTEGER, created_at TEXT, UNIQUE(event_id,student_id));
    CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY, user_id INTEGER, message TEXT, created_at TEXT, read INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, actor TEXT, action TEXT, detail TEXT, created_at TEXT);
    ''')
    migrate_columns(c,'venues',{'building':"TEXT DEFAULT ''",'facilities':"TEXT DEFAULT ''",'description':"TEXT DEFAULT ''"})
    migrate_columns(c,'events',{'objectives':"TEXT DEFAULT ''",'actual_attendees':'INTEGER DEFAULT 0'})
    migrate_columns(c,'expenses',{'category':"TEXT DEFAULT 'Other'",'status':"TEXT DEFAULT 'Recorded'"})
    migrate_columns(c,'registrations',{'status':"TEXT NOT NULL DEFAULT 'Registered'"})
    if q.execute('SELECT COUNT(*) FROM users').fetchone()[0]==0:
        users=[('Aarav Admin','admin@schoolflow.demo','admin123','Admin','Administration'),('Dr. Meera Shah','principal@schoolflow.demo','demo123','Principal','Administration'),('Riya Patel','teacher@schoolflow.demo','demo123','Teacher','Science'),('Karan Desai','hod@schoolflow.demo','demo123','Department Head','Cultural'),('Anaya Shah','hod.science@schoolflow.demo','demo123','Department Head','Science'),('Student Demo','student@schoolflow.demo','demo123','Student','Student Council')]
        q.executemany('INSERT INTO users(name,email,password,role,department) VALUES(?,?,?,?,?)',
                      [(n,e,generate_password_hash(p),r,dep) for n,e,p,r,dep in users])
        q.executemany('INSERT INTO venues(name,capacity,location) VALUES(?,?,?)',[('Main Auditorium',500,'Academic Block'),('Central Ground',1200,'Sports Complex'),('Seminar Hall A',120,'Block A'),('Innovation Lab',60,'Technology Block')])
        admin=q.execute("SELECT id FROM users WHERE role='Teacher'").fetchone()[0]
        vals=[('Annual Science Expo','Student innovation and project exhibition.','Academic',admin,'Science',1,'2026-12-18','10:00','16:00',350,45000,'Approved',datetime.now().isoformat()),('Cultural Evening','Inter-department performances and activities.','Cultural',admin,'Cultural',2,'2026-12-22','17:00','21:00',800,75000,'Pending',datetime.now().isoformat()),('AI & Robotics Workshop','Hands-on workshop for senior students.','Workshop',admin,'Science',3,'2026-12-27','09:30','13:00',100,18000,'Pending',datetime.now().isoformat())]
        q.executemany('''INSERT INTO events(title,description,category,organizer_id,department,venue_id,event_date,start_time,end_time,attendees,budget,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',vals)
    else:
        for user in q.execute('SELECT id,password FROM users').fetchall():
            if not str(user['password']).startswith('scrypt:') and not str(user['password']).startswith('pbkdf2:'):
                q.execute('UPDATE users SET password=? WHERE id=?',
                          (generate_password_hash(user['password']),user['id']))
        q.execute('''INSERT OR IGNORE INTO users(name,email,password,role,department)
            VALUES(?,?,?,?,?)''',('Anaya Shah','hod.science@schoolflow.demo',
            generate_password_hash('demo123'),'Department Head','Science'))
    c.commit(); c.close()
init_db()

def login_required(f):
    @wraps(f)
    def w(*a,**kw):
        if 'uid' not in session: return jsonify({'error':'Please sign in'}),401
        return f(*a,**kw)
    return w

def log(actor,action,detail):
    c=db(); c.execute('INSERT INTO audit(actor,action,detail,created_at) VALUES(?,?,?,?)',(actor,action,detail,datetime.now().isoformat(timespec='seconds'))); c.commit(); c.close()

@app.route('/')
def home():
    if 'uid' not in session: return render_template('login.html')
    return render_template('index.html', user=dict(session))

@app.post('/api/login')
def api_login():
    d=request.get_json(silent=True) or {}
    c=db()
    u=c.execute('SELECT * FROM users WHERE email=?',(str(d.get('email','')).strip().lower(),)).fetchone()
    c.close()
    if not u or not check_password_hash(u['password'],str(d.get('password',''))):
        return jsonify({'error':'Invalid email or password'}),401
    session.update(uid=u['id'],name=u['name'],email=u['email'],role=u['role'],department=u['department'])
    log(u['name'],'LOGIN','Signed in'); return jsonify({'ok':True,'role':u['role']})
@app.post('/api/logout')
def logout(): session.clear(); return jsonify({'ok':True})

@app.get('/api/data')
@login_required
def data():
    c=db(); role=session['role']; uid=session['uid']
    events=c.execute('''SELECT e.*,v.name venue,u.name organizer,(SELECT COUNT(*) FROM registrations r
        WHERE r.event_id=e.id AND r.status IN ('Registered','Attended')) registered
        FROM events e LEFT JOIN venues v ON v.id=e.venue_id
        LEFT JOIN users u ON u.id=e.organizer_id ORDER BY e.event_date,e.start_time''').fetchall()
    events=[e for e in events if can_access_event(e,allow_student=True)]
    venues=c.execute('SELECT * FROM venues ORDER BY name').fetchall()
    expenses=c.execute('''SELECT x.*,e.title event_title FROM expenses x JOIN events e ON e.id=x.event_id
        ORDER BY x.id DESC''').fetchall() if role in ('Admin','Principal') else []
    if role in ('Teacher','Department Head'):
        expenses=c.execute('''SELECT x.*,e.title event_title FROM expenses x JOIN events e ON e.id=x.event_id
            WHERE e.department=? ORDER BY x.id DESC''',(session['department'],)).fetchall()
    notifs=c.execute('SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 8',(uid,)).fetchall()
    audit=c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 12').fetchall() if role in ('Admin','Principal') else []
    registrations=c.execute('''SELECT r.*,e.title event_title,e.event_date FROM registrations r
        JOIN events e ON e.id=r.event_id WHERE r.student_id=? ORDER BY r.id DESC''',(uid,)).fetchall() if role=='Student' else []
    tasks=c.execute('''SELECT t.*,e.title event_title,u.name assignee FROM event_tasks t
        JOIN events e ON e.id=t.event_id LEFT JOIN users u ON u.id=t.assigned_to
        ORDER BY t.due_date''').fetchall()
    if role=='Student':
        tasks=[]
    elif role=='Teacher':
        tasks=[t for t in tasks if any(e['id']==t['event_id'] for e in events)]
    elif role=='Department Head':
        tasks=[t for t in tasks if any(e['id']==t['event_id'] for e in events)]
    counts={'total':len(events),'pending':sum(e['status']=='Pending' for e in events),'approved':sum(e['status']=='Approved' for e in events),'rejected':sum(e['status']=='Rejected' for e in events),'budget':0 if role=='Student' else sum(e['budget'] or 0 for e in events),'registrations':sum(e['registered'] for e in events)}
    users=c.execute("SELECT id,name,role,department FROM users WHERE role IN ('Admin','Teacher','Department Head','Principal') ORDER BY name").fetchall() if role in ('Admin','Teacher','Department Head') else []
    c.close()
    event_data=[dict(x) for x in events]
    if role=='Student':
        for event in event_data:
            for key in ('budget','organizer_id','organizer','objectives'):
                event.pop(key,None)
    return jsonify({'events':event_data,'venues':[dict(x) for x in venues],
        'expenses':[dict(x) for x in expenses],'notifications':[dict(x) for x in notifs],
        'audit':[dict(x) for x in audit],'registrations':[dict(x) for x in registrations],
        'tasks':[dict(x) for x in tasks],'users':[dict(x) for x in users],
        'counts':counts,'user':dict(session)})

@app.post('/api/events')
@login_required
def create_event():
    if not has_role('Admin','Teacher','Department Head'):
        return jsonify({'error':'Only event coordinators can create events'}),403
    d=request.get_json(silent=True) or {}
    required=['title','category','venue_id','event_date','start_time','end_time','attendees','budget']
    if any(str(d.get(k,'')).strip()=='' for k in required):
        return jsonify({'error':'Please complete all required fields'}),400
    title=str(d['title']).strip()
    if len(title)>120:
        return jsonify({'error':'Event title must be 120 characters or fewer'}),400
    try:
        event_day=date.fromisoformat(str(d['event_date']))
        venue_id=positive_int(d['venue_id'],'Venue')
        attendees=positive_int(d['attendees'],'Expected attendees')
        budget=nonnegative_amount(d['budget'],'Budget')
        start=datetime.strptime(str(d['start_time']),'%H:%M').time()
        end=datetime.strptime(str(d['end_time']),'%H:%M').time()
    except ValueError as ex:
        return jsonify({'error':str(ex) or 'Use a valid event date and time'}),400
    if event_day<date.today():
        return jsonify({'error':'Event date cannot be in the past'}),400
    if end<=start:
        return jsonify({'error':'End time must be after start time'}),400
    c=db()
    c.execute('BEGIN IMMEDIATE')
    venue=c.execute('SELECT * FROM venues WHERE id=?',(venue_id,)).fetchone()
    if not venue or not venue['available']:
        c.rollback(); c.close()
        return jsonify({'error':'Select an available venue'}),400
    if attendees>venue['capacity']:
        c.rollback(); c.close()
        return jsonify({'error':'Expected attendees exceed venue capacity'}),400
    overlap=c.execute('''SELECT e.title FROM events e WHERE e.venue_id=? AND e.event_date=?
        AND e.status NOT IN ('Rejected','Cancelled')
        AND NOT(e.end_time<=? OR e.start_time>=?)''',
        (venue_id,event_day.isoformat(),start.strftime('%H:%M'),end.strftime('%H:%M'))).fetchone()
    if overlap:
        c.rollback(); c.close()
        return jsonify({'error':'Venue conflict with '+overlap['title']+'. Choose another slot.'}),409
    cur=c.execute('''INSERT INTO events(title,description,category,organizer_id,department,venue_id,event_date,start_time,end_time,attendees,budget,status,created_at,objectives)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(title,str(d.get('description',''))[:4000],str(d['category'])[:60],
        session['uid'],session['department'],venue_id,event_day.isoformat(),start.strftime('%H:%M'),
        end.strftime('%H:%M'),attendees,budget,'Pending',datetime.now().isoformat(timespec='seconds'),
        str(d.get('objectives',''))[:2000]))
    eid=cur.lastrowid
    c.execute('INSERT OR IGNORE INTO approval_steps(event_id,step_no,approver_role) VALUES(?,?,?)',(eid,1,'Department Head'))
    c.execute('INSERT OR IGNORE INTO approval_steps(event_id,step_no,approver_role) VALUES(?,?,?)',(eid,2,'Principal'))
    reviewers=c.execute("SELECT id FROM users WHERE role='Principal' OR (role='Department Head' AND department=?)",
                        (session['department'],)).fetchall()
    for reviewer in reviewers:
        c.execute('INSERT INTO notifications(user_id,message,created_at) VALUES(?,?,?)',
                  (reviewer['id'],f"Approval required: {title}",datetime.now().isoformat(timespec='seconds')))
    c.commit(); c.close(); log(session['name'],'EVENT_CREATED',d['title']); return jsonify({'ok':True,'id':eid})

@app.post('/api/events/<int:eid>/decision')
@login_required
def decision(eid):
    # Kept for older clients, but this path follows the same ordered workflow.
    d=request.get_json(silent=True) or {}
    return apply_approval_step(eid,d)

def apply_approval_step(eid,d):
    decision=d.get('status')
    if decision not in ('Approved','Rejected'):
        return jsonify({'error':'Decision must be Approved or Rejected'}),400
    comments=str(d.get('comments','')).strip()
    if len(comments)>1000:
        return jsonify({'error':'Approval comments must be 1,000 characters or fewer'}),400
    c=db()
    c.execute('BEGIN IMMEDIATE')
    e=c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
    if not e:
        c.rollback(); c.close()
        return jsonify({'error':'Event not found'}),404
    if e['status']!='Pending':
        c.rollback(); c.close()
        return jsonify({'error':'This event is not awaiting approval'}),409
    step=c.execute('''SELECT * FROM approval_steps WHERE event_id=? AND status='Pending'
        ORDER BY step_no LIMIT 1''',(eid,)).fetchone()
    if not step:
        c.rollback(); c.close()
        return jsonify({'error':'Approval workflow is not initialized'}),409
    role=session.get('role')
    if role!='Admin' and role!=step['approver_role']:
        c.rollback(); c.close()
        return jsonify({'error':'This approval step is assigned to '+step['approver_role']}),403
    if role=='Department Head' and e['department']!=session.get('department'):
        c.rollback(); c.close()
        return jsonify({'error':'You can only review events in your department'}),403
    now=datetime.now().isoformat(timespec='seconds')
    c.execute('''UPDATE approval_steps SET status=?,approver_id=?,comments=?,decided_at=?
        WHERE id=? AND status='Pending' ''',(decision,session['uid'],comments,now,step['id']))
    remaining=c.execute("SELECT COUNT(*) FROM approval_steps WHERE event_id=? AND status='Pending'",
                        (eid,)).fetchone()[0]
    new_status='Rejected' if decision=='Rejected' else ('Approved' if remaining==0 else 'Pending')
    c.execute('UPDATE events SET status=? WHERE id=?',(new_status,eid))
    c.execute('INSERT INTO notifications(user_id,message,created_at) VALUES(?,?,?)',
              (e['organizer_id'],f"Approval stage {step['step_no']} {decision.lower()} for {e['title']}.",now))
    if decision=='Approved' and remaining:
        principal=c.execute("SELECT id FROM users WHERE role='Principal' LIMIT 1").fetchone()
        if principal:
            c.execute('INSERT INTO notifications(user_id,message,created_at) VALUES(?,?,?)',
                      (principal['id'],f"Final approval required: {e['title']}",now))
    c.commit(); c.close()
    log(session['name'],'APPROVAL_STEP_'+decision.upper(),f'Event {eid}, step {step["step_no"]}')
    return jsonify({'ok':True,'event_status':new_status,'stage':step['step_no']})

@app.post('/api/events/<int:eid>/register')
@login_required
def register(eid):
    if session['role']!='Student': return jsonify({'error':'Only student accounts can register'}),403
    c=db(); c.execute('BEGIN IMMEDIATE')
    e=c.execute('SELECT * FROM events WHERE id=? AND status="Approved"',(eid,)).fetchone()
    if not e: c.close(); return jsonify({'error':'Event is not open for registration'}),400
    if e['attendees'] and c.execute("SELECT COUNT(*) FROM registrations WHERE event_id=? AND status='Registered'",(eid,)).fetchone()[0]>=e['attendees']:
        c.rollback(); c.close(); return jsonify({'error':'This event has reached its registration capacity'}),409
    existing=c.execute('SELECT status FROM registrations WHERE event_id=? AND student_id=?',
                       (eid,session['uid'])).fetchone()
    if existing and existing['status'] in ('Registered','Attended'):
        c.rollback(); c.close(); return jsonify({'error':'You are already registered'}),409
    try:
        if existing:
            c.execute("UPDATE registrations SET status='Registered',created_at=? WHERE event_id=? AND student_id=?",
                      (datetime.now().isoformat(timespec='seconds'),eid,session['uid']))
        else:
            c.execute('INSERT INTO registrations(event_id,student_id,created_at,status) VALUES(?,?,?,"Registered")',
                      (eid,session['uid'],datetime.now().isoformat(timespec='seconds')))
        c.commit()
    except sqlite3.IntegrityError: c.close(); return jsonify({'error':'You are already registered'}),409
    c.close(); log(session['name'],'EVENT_REGISTERED',e['title']); return jsonify({'ok':True})

@app.delete('/api/events/<int:eid>/register')
@login_required
def cancel_registration(eid):
    if session['role']!='Student':
        return jsonify({'error':'Only student accounts can cancel registrations'}),403
    c=db()
    cur=c.execute("UPDATE registrations SET status='Cancelled' WHERE event_id=? AND student_id=? AND status='Registered'",
                  (eid,session['uid']))
    c.commit(); c.close()
    if not cur.rowcount:
        return jsonify({'error':'Active registration not found'}),404
    log(session['name'],'REGISTRATION_CANCELLED',f'Event {eid}')
    return jsonify({'ok':True})

@app.get('/api/events/<int:eid>/registrations')
@login_required
def event_registrations(eid):
    c=db(); event=event_for_user(c,eid)
    if not event:
        c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    rows=c.execute('''SELECT r.id,r.status,r.created_at,u.name,u.email,u.department
        FROM registrations r JOIN users u ON u.id=r.student_id WHERE r.event_id=?
        ORDER BY u.name''',(eid,)).fetchall()
    c.close(); return jsonify([dict(row) for row in rows])

@app.patch('/api/registrations/<int:registration_id>')
@login_required
def update_registration(registration_id):
    d=request.get_json(silent=True) or {}; status=d.get('status')
    if status not in ('Registered','Cancelled','Attended','Not Attended'):
        return jsonify({'error':'Invalid registration status'}),400
    c=db()
    row=c.execute('''SELECT r.*,e.organizer_id,e.department FROM registrations r
        JOIN events e ON e.id=r.event_id WHERE r.id=?''',(registration_id,)).fetchone()
    if not row:
        c.close(); return jsonify({'error':'Registration not found'}),404
    if session.get('role')=='Student':
        c.close(); return jsonify({'error':'Students cannot change attendance status'}),403
    if not can_access_event(row):
        c.close(); return jsonify({'error':'Not authorized'}),403
    c.execute('UPDATE registrations SET status=? WHERE id=?',(status,registration_id))
    c.execute('''UPDATE events SET actual_attendees=(SELECT COUNT(*) FROM registrations
        WHERE event_id=? AND status='Attended') WHERE id=(SELECT event_id FROM registrations WHERE id=?)''',
        (row['event_id'],registration_id))
    c.commit(); c.close()
    log(session['name'],'REGISTRATION_STATUS_CHANGED',f'{registration_id}: {status}')
    return jsonify({'ok':True})

@app.get('/api/events/<int:eid>/registrations.csv')
@login_required
def export_registrations(eid):
    c=db(); event=event_for_user(c,eid)
    if not event:
        c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    rows=c.execute('''SELECT u.name,u.email,u.department,r.status,r.created_at
        FROM registrations r JOIN users u ON u.id=r.student_id
        WHERE r.event_id=? ORDER BY u.name''',(eid,)).fetchall()
    c.close(); output=io.StringIO(); writer=csv.writer(output)
    writer.writerow(['Name','Email','Department','Status','Registered at'])
    writer.writerows([tuple(row) for row in rows])
    return app.response_class('\ufeff'+output.getvalue(),mimetype='text/csv',
        headers={'Content-Disposition':f'attachment; filename=event-{eid}-registrations.csv'})
@app.post('/api/expenses')
@login_required
def add_expense():
    if not has_role('Admin','Teacher','Department Head'):
        return jsonify({'error':'Not authorized'}),403
    d=request.get_json(silent=True) or {}
    item=str(d.get('item','')).strip()
    try:
        amount=nonnegative_amount(d.get('amount'), 'Expense amount')
        eid=positive_int(d.get('event_id'),'Event')
    except ValueError as ex:
        return jsonify({'error':str(ex)}),400
    if amount<=0 or not item or len(item)>120:
        return jsonify({'error':'Enter a valid expense item and positive amount'}),400
    c=db(); event=event_for_user(c,eid)
    if not event:
        c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    c.execute('INSERT INTO expenses(event_id,item,amount,notes,category,status,created_at) VALUES(?,?,?,?,?,?,?)',
        (eid,item,amount,str(d.get('notes',''))[:1000],str(d.get('category','Other'))[:60],
         'Recorded',datetime.now().isoformat(timespec='seconds')))
    c.commit(); c.close(); log(session['name'],'EXPENSE_ADDED',item); return jsonify({'ok':True})

@app.get('/api/export')
@login_required
def export():
    if session.get('role')=='Student':
        return jsonify({'error':'Event report exports are available to staff'}),403
    c=db(); rows=c.execute('''SELECT e.organizer_id,e.title,e.category,e.department,v.name venue,e.event_date,e.start_time,e.end_time,e.attendees,e.budget,e.status,COALESCE(SUM(x.amount),0) actual_expenses FROM events e LEFT JOIN venues v ON v.id=e.venue_id LEFT JOIN expenses x ON x.event_id=e.id GROUP BY e.id ORDER BY e.event_date''').fetchall(); c.close()
    rows=[row for row in rows if can_access_event(row,allow_student=True)]
    if session.get('role')=='Student':
        rows=[row for row in rows if row['status']=='Approved']
    s=io.StringIO(); w=csv.writer(s); w.writerow(rows[0].keys() if rows else ['No data']); [w.writerow(tuple(r)) for r in rows]
    return app.response_class('\ufeff'+s.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=schoolflow_event_report.csv'})

@app.post('/api/notifications/read')
@login_required
def read_notifications():
    c=db(); c.execute('UPDATE notifications SET read=1 WHERE user_id=?',(session['uid'],)); c.commit(); c.close(); return jsonify({'ok':True})

@app.get('/docs/<path:filename>')
def project_docs(filename):
    from flask import send_from_directory
    return send_from_directory(os.path.join(BASE,'docs'),filename)


# -----------------------------------------------------------------------------
# Advanced research-project modules: staged approvals, document intelligence,
# tasks, feedback, analytics and calendar interoperability.
# -----------------------------------------------------------------------------
def init_advanced_db():
    c=db(); c.executescript('''
    CREATE TABLE IF NOT EXISTS approval_steps(
      id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, step_no INTEGER NOT NULL,
      approver_role TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Pending',
      approver_id INTEGER, comments TEXT DEFAULT '', decided_at TEXT,
      UNIQUE(event_id,step_no));
    CREATE TABLE IF NOT EXISTS event_tasks(
      id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, title TEXT NOT NULL,
      assigned_to INTEGER, due_date TEXT, status TEXT NOT NULL DEFAULT 'Open',
      created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS event_documents(
      id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, uploader_id INTEGER NOT NULL,
      filename TEXT NOT NULL, stored_name TEXT NOT NULL, extracted_text TEXT DEFAULT '',
      document_type TEXT DEFAULT 'Supporting document', created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS event_feedback(
      id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, student_id INTEGER NOT NULL,
      rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), comments TEXT DEFAULT '',
      created_at TEXT NOT NULL, UNIQUE(event_id,student_id));
    CREATE TABLE IF NOT EXISTS resources(
      id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, quantity INTEGER NOT NULL DEFAULT 1,
      notes TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS event_resource_requests(
      id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, resource_id INTEGER NOT NULL,
      quantity INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'Requested',
      UNIQUE(event_id,resource_id));
    ''')
    migrate_columns(c,'event_tasks',{'description':"TEXT DEFAULT ''",'priority':"TEXT NOT NULL DEFAULT 'Medium'"})
    migrate_columns(c,'event_resource_requests',{'requested_by':'INTEGER','approved_by':'INTEGER','returned_at':'TEXT'})
    migrate_columns(c,'event_documents',{'review_status':"TEXT NOT NULL DEFAULT 'Pending review'",'reviewed_by':'INTEGER','reviewed_at':'TEXT'})
    if c.execute('SELECT COUNT(*) FROM resources').fetchone()[0] == 0:
      c.executemany('INSERT INTO resources(name,quantity,notes) VALUES(?,?,?)',[
        ('Projector',8,'HD projectors'),('Wireless Microphone',12,'Rechargeable microphones'),
        ('Speaker System',4,'Portable PA systems'),('Folding Chairs',600,'Standard event chairs'),
        ('Display Panel',3,'Large-format display panels')])
    c.execute('''INSERT OR IGNORE INTO approval_steps(event_id,step_no,approver_role)
        SELECT id,1,'Department Head' FROM events WHERE status='Pending' ''')
    c.execute('''INSERT OR IGNORE INTO approval_steps(event_id,step_no,approver_role)
        SELECT id,2,'Principal' FROM events WHERE status='Pending' ''')
    c.commit(); c.close()

init_advanced_db()

@app.get('/api/analytics')
@login_required
def advanced_analytics():
    if session.get('role')=='Student':
        return jsonify({'error':'Analytics are available to staff'}),403
    c=db()
    visible=c.execute('SELECT id,status,organizer_id,department FROM events').fetchall()
    visible=[row['id'] for row in visible if can_access_event(row)]
    if not visible:
        c.close(); return jsonify({'monthly':[],'categories':[],'budgets':[],'venues':[]})
    marks=','.join('?' for _ in visible)
    by_month=c.execute(f"SELECT substr(event_date,1,7) month,COUNT(*) total FROM events WHERE id IN ({marks}) GROUP BY month ORDER BY month",visible).fetchall()
    by_category=c.execute(f'SELECT category,COUNT(*) total FROM events WHERE id IN ({marks}) GROUP BY category ORDER BY total DESC',visible).fetchall()
    spend=c.execute('''SELECT e.title,e.budget,COALESCE(SUM(x.amount),0) actual,
       ROUND(CASE WHEN e.budget>0 THEN COALESCE(SUM(x.amount),0)*100.0/e.budget ELSE 0 END,1) utilization
       FROM events e LEFT JOIN expenses x ON x.event_id=e.id WHERE e.id IN ('''+marks+''') GROUP BY e.id ORDER BY e.event_date''',visible).fetchall()
    venue=c.execute('''SELECT v.name,COUNT(e.id) bookings FROM venues v LEFT JOIN events e
       ON e.venue_id=v.id AND e.status NOT IN ('Rejected','Cancelled') AND e.id IN ('''+marks+''')
       GROUP BY v.id ORDER BY bookings DESC''',visible).fetchall()
    c.close(); return jsonify({'monthly':[dict(x) for x in by_month], 'categories':[dict(x) for x in by_category], 'budgets':[dict(x) for x in spend], 'venues':[dict(x) for x in venue]})

@app.get('/api/approvals/<int:eid>')
@login_required
def approval_history(eid):
    c=db(); e=c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
    if not e or not can_access_event(e,allow_student=False):
        c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    rows=c.execute('''SELECT a.*,u.name approver_name FROM approval_steps a LEFT JOIN users u ON u.id=a.approver_id WHERE a.event_id=? ORDER BY step_no''',(eid,)).fetchall(); c.close()
    return jsonify([dict(x) for x in rows])

@app.post('/api/events/<int:eid>/initialize-workflow')
@login_required
def initialize_workflow(eid):
    if session['role'] not in ['Admin','Teacher','Department Head']: return jsonify({'error':'Not authorized'}),403
    c=db(); e=event_for_user(c,eid)
    if not e: c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    if e['status']!='Pending': c.close(); return jsonify({'error':'Only pending events may have an approval workflow'}),409
    c.execute('INSERT OR IGNORE INTO approval_steps(event_id,step_no,approver_role) VALUES(?,?,?)',(eid,1,'Department Head'))
    c.execute('INSERT OR IGNORE INTO approval_steps(event_id,step_no,approver_role) VALUES(?,?,?)',(eid,2,'Principal'))
    c.commit(); c.close(); return jsonify({'ok':True,'message':'Two-stage approval workflow initialized'})

@app.post('/api/events/<int:eid>/approve-step')
@login_required
def approve_step(eid):
    return apply_approval_step(eid,request.get_json(silent=True) or {})

@app.get('/api/tasks')
@login_required
def list_tasks():
    c=db()
    rows=c.execute('''SELECT t.*,e.title event_title,e.organizer_id,e.department,u.name assignee
        FROM event_tasks t JOIN events e ON e.id=t.event_id
        LEFT JOIN users u ON u.id=t.assigned_to ORDER BY t.due_date''').fetchall()
    if session.get('role')=='Student':
        rows=[]
    else:
        rows=[t for t in rows if can_access_event(t)]
    c.close()
    return jsonify([dict(x) for x in rows])

@app.post('/api/tasks')
@login_required
def create_task():
    if session['role'] not in ['Admin','Teacher','Department Head']: return jsonify({'error':'Not authorized'}),403
    d=request.get_json(silent=True) or {}; title=(d.get('title') or '').strip()
    try:
        eid=positive_int(d.get('event_id'),'Event')
        assignee=positive_int(d['assigned_to'],'Assignee') if d.get('assigned_to') else None
    except ValueError as ex:
        return jsonify({'error':str(ex)}),400
    if not title or not eid: return jsonify({'error':'Task title and event are required'}),400
    if len(title)>120:
        return jsonify({'error':'Task title must be 120 characters or fewer'}),400
    priority=d.get('priority','Medium')
    if priority not in ('Low','Medium','High'):
        return jsonify({'error':'Priority must be Low, Medium or High'}),400
    due_date=d.get('due_date')
    if due_date:
        try:
            due_date=date.fromisoformat(str(due_date)).isoformat()
        except ValueError:
            return jsonify({'error':'Due date must be a valid ISO date'}),400
    c=db(); event=event_for_user(c,eid)
    if not event:
        c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    if assignee:
        assignee_row=c.execute('SELECT id,role FROM users WHERE id=?',(assignee,)).fetchone()
        if not assignee_row or assignee_row['role']=='Student':
            c.close(); return jsonify({'error':'Assign the task to an existing staff member'}),400
    cur=c.execute('''INSERT INTO event_tasks(event_id,title,description,assigned_to,due_date,status,priority,created_at)
        VALUES(?,?,?,?,?,'Open',?,?)''',(eid,title,str(d.get('description',''))[:2000],assignee,
        due_date,priority,datetime.now().isoformat(timespec='seconds')))
    c.commit(); tid=cur.lastrowid; c.close(); log(session['name'],'TASK_CREATED',title)
    return jsonify({'ok':True,'id':tid})

@app.patch('/api/tasks/<int:tid>')
@login_required
def update_task(tid):
    d=request.get_json(silent=True) or {}; status=d.get('status')
    if status not in ['Open','To Do','In Progress','Completed','Blocked']: return jsonify({'error':'Invalid task status'}),400
    c=db()
    task=c.execute('''SELECT t.*,e.organizer_id,e.department FROM event_tasks t
        JOIN events e ON e.id=t.event_id WHERE t.id=?''',(tid,)).fetchone()
    if not task:
        c.close(); return jsonify({'error':'Task not found'}),404
    if not can_access_event(task) and task['assigned_to']!=session.get('uid'):
        c.close(); return jsonify({'error':'Not authorized'}),403
    status='Open' if status=='To Do' else status
    c.execute('UPDATE event_tasks SET status=? WHERE id=?',(status,tid))
    c.commit(); c.close()
    log(session['name'],'TASK_STATUS_CHANGED',f'{tid}: {status}'); return jsonify({'ok':True})

@app.get('/api/resources')
@login_required
def list_resources():
    if session.get('role')=='Student':
        return jsonify({'error':'Resource inventory is available to staff'}),403
    c=db(); rows=c.execute('''SELECT r.*,r.quantity-COALESCE((
        SELECT SUM(er.quantity) FROM event_resource_requests er
        JOIN events e ON e.id=er.event_id WHERE er.resource_id=r.id AND er.status='Approved'
        AND e.event_date=date('now')),0) available_today FROM resources r ORDER BY r.name''').fetchall()
    c.close(); return jsonify([dict(x) for x in rows])

@app.post('/api/resources')
@login_required
def create_resource():
    if not has_role('Admin'):
        return jsonify({'error':'Only administrators can add inventory'}),403
    d=request.get_json(silent=True) or {}; name=str(d.get('name','')).strip()
    try:
        quantity=positive_int(d.get('quantity'),'Quantity')
    except ValueError as ex:
        return jsonify({'error':str(ex)}),400
    if not name or len(name)>100:
        return jsonify({'error':'Enter a resource name of 100 characters or fewer'}),400
    c=db()
    try:
        cur=c.execute('INSERT INTO resources(name,quantity,notes) VALUES(?,?,?)',
                      (name,quantity,str(d.get('notes',''))[:500]))
        c.commit()
    except sqlite3.IntegrityError:
        c.close(); return jsonify({'error':'A resource with that name already exists'}),409
    rid=cur.lastrowid; c.close()
    return jsonify({'ok':True,'id':rid}),201

@app.get('/api/venues')
@login_required
def list_venues():
    c=db(); rows=c.execute('''SELECT v.*,COUNT(CASE WHEN e.status NOT IN ('Rejected','Cancelled')
        THEN e.id END) bookings FROM venues v LEFT JOIN events e ON e.venue_id=v.id
        GROUP BY v.id ORDER BY v.name''').fetchall()
    c.close(); return jsonify([dict(x) for x in rows])

@app.post('/api/venues')
@login_required
def create_venue():
    if not has_role('Admin'):
        return jsonify({'error':'Only administrators can manage venues'}),403
    d=request.get_json(silent=True) or {}; name=str(d.get('name','')).strip()
    try:
        capacity=positive_int(d.get('capacity'),'Capacity')
    except ValueError as ex:
        return jsonify({'error':str(ex)}),400
    if not name or len(name)>100:
        return jsonify({'error':'Enter a venue name of 100 characters or fewer'}),400
    c=db()
    try:
        cur=c.execute('''INSERT INTO venues(name,capacity,location,building,facilities,description,available)
            VALUES(?,?,?,?,?,?,?)''',(name,capacity,str(d.get('location',''))[:100],
            str(d.get('building',''))[:100],str(d.get('facilities',''))[:500],
            str(d.get('description',''))[:1000],1 if d.get('available',True) else 0))
        c.commit()
    except sqlite3.IntegrityError:
        c.close(); return jsonify({'error':'A venue with that name already exists'}),409
    vid=cur.lastrowid; c.close()
    return jsonify({'ok':True,'id':vid}),201

@app.post('/api/events/<int:eid>/resource-request')
@login_required
def create_resource_request(eid):
    if not has_role('Admin','Teacher','Department Head'):
        return jsonify({'error':'Not authorized'}),403
    d=request.get_json(silent=True) or {}
    try:
        rid=positive_int(d.get('resource_id'),'Resource')
        qty=positive_int(d.get('quantity',1),'Quantity')
    except ValueError as ex:
        return jsonify({'error':str(ex)}),400
    c=db(); r=c.execute('SELECT * FROM resources WHERE id=?',(rid,)).fetchone()
    e=event_for_user(c,eid)
    if not r or not e:
        c.close(); return jsonify({'error':'Event or resource not found'}),404
    if qty>r['quantity']:
        c.close(); return jsonify({'error':'Requested quantity exceeds available inventory'}),409
    c.execute('''INSERT INTO event_resource_requests(event_id,resource_id,quantity,status,requested_by)
        VALUES(?,?,?,'Requested',?)
        ON CONFLICT(event_id,resource_id) DO UPDATE SET quantity=excluded.quantity,
        status='Requested',requested_by=excluded.requested_by,approved_by=NULL,returned_at=NULL''',
        (eid,rid,qty,session['uid']))
    c.commit(); c.close(); log(session['name'],'RESOURCE_REQUESTED',f'{r["name"]} x{qty} for event {eid}'); return jsonify({'ok':True})

@app.get('/api/events/<int:eid>/resources')
@login_required
def event_resources(eid):
    c=db()
    if not event_for_user(c,eid):
        c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    rows=c.execute('''SELECT er.*,r.name resource_name FROM event_resource_requests er
        JOIN resources r ON r.id=er.resource_id WHERE er.event_id=?''',(eid,)).fetchall()
    c.close(); return jsonify([dict(x) for x in rows])

@app.patch('/api/resource-requests/<int:request_id>')
@login_required
def update_resource_request(request_id):
    if not has_role('Admin','Department Head'):
        return jsonify({'error':'Not authorized'}),403
    d=request.get_json(silent=True) or {}
    status=d.get('status')
    if status not in ('Approved','Rejected','Returned'):
        return jsonify({'error':'Status must be Approved, Rejected or Returned'}),400
    c=db()
    row=c.execute('''SELECT er.*,e.event_date,e.organizer_id,e.department,r.quantity available,r.name
        FROM event_resource_requests er JOIN events e ON e.id=er.event_id
        JOIN resources r ON r.id=er.resource_id WHERE er.id=?''',(request_id,)).fetchone()
    if not row:
        c.close(); return jsonify({'error':'Resource request not found'}),404
    if not can_access_event(row):
        c.close(); return jsonify({'error':'Not authorized for this department'}),403
    if status=='Approved':
        used=c.execute('''SELECT COALESCE(SUM(er.quantity),0) FROM event_resource_requests er
            JOIN events e ON e.id=er.event_id WHERE er.resource_id=? AND e.event_date=?
            AND er.status='Approved' AND er.id!=?''',
            (row['resource_id'],row['event_date'],request_id)).fetchone()[0]
        if used+row['quantity']>row['available']:
            c.close(); return jsonify({'error':'Not enough inventory is available for this date'}),409
    returned_at=datetime.now().isoformat(timespec='seconds') if status=='Returned' else None
    c.execute('UPDATE event_resource_requests SET status=?,approved_by=?,returned_at=? WHERE id=?',
              (status,session['uid'],returned_at,request_id))
    c.commit(); c.close()
    log(session['name'],'RESOURCE_REQUEST_'+status.upper(),row['name'])
    return jsonify({'ok':True})

@app.post('/api/events/<int:eid>/feedback')
@login_required
def submit_feedback(eid):
    if session['role']!='Student': return jsonify({'error':'Only students can submit feedback'}),403
    d=request.get_json(silent=True) or {}
    try:
        rating=int(d.get('rating',0))
    except (TypeError,ValueError):
        return jsonify({'error':'Rating must be a number from 1 to 5'}),400
    comments=(d.get('comments') or '')[:1000]
    if rating not in range(1,6): return jsonify({'error':'Rating must be between 1 and 5'}),400
    c=db(); e=c.execute("SELECT id,event_date FROM events WHERE id=? AND status='Approved'",(eid,)).fetchone()
    if not e: c.close(); return jsonify({'error':'Approved event not found'}),404
    if not c.execute("SELECT id FROM registrations WHERE event_id=? AND student_id=? AND status IN ('Registered','Attended')",
                      (eid,session['uid'])).fetchone():
        c.close(); return jsonify({'error':'Register for this event before submitting feedback'}),403
    try: c.execute('INSERT INTO event_feedback(event_id,student_id,rating,comments,created_at) VALUES(?,?,?,?,?)',(eid,session['uid'],rating,comments,datetime.now().isoformat(timespec='seconds'))); c.commit()
    except sqlite3.IntegrityError: c.close(); return jsonify({'error':'Feedback already submitted'}),409
    c.close(); return jsonify({'ok':True})

@app.get('/api/events/<int:eid>/feedback')
@login_required
def event_feedback(eid):
    if session['role'] not in ['Admin','Teacher','Principal','Department Head']: return jsonify({'error':'Not authorized'}),403
    c=db()
    if not event_for_user(c,eid):
        c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    rows=c.execute('SELECT rating,comments,created_at FROM event_feedback WHERE event_id=? ORDER BY id DESC',(eid,)).fetchall()
    avg=c.execute('SELECT AVG(rating) FROM event_feedback WHERE event_id=?',(eid,)).fetchone()[0]
    c.close(); return jsonify({'average_rating':round(avg,2) if avg else None,'responses':[dict(x) for x in rows]})

@app.get('/api/calendar.ics')
@login_required
def calendar_ics():
    c=db(); rows=c.execute("SELECT e.*,v.name venue FROM events e LEFT JOIN venues v ON v.id=e.venue_id WHERE e.status='Approved' ORDER BY event_date,start_time").fetchall(); c.close()
    def dt(day,t): return datetime.strptime(day+' '+t,'%Y-%m-%d %H:%M').strftime('%Y%m%dT%H%M00')
    def escape_ical(value):
        return str(value or '').replace('\\','\\\\').replace(';','\\;').replace(',','\\,').replace('\r\n','\\n').replace('\n','\\n').replace('\r','\\n')
    lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//SchoolFlow//Event Calendar//EN']
    for e in rows:
      lines += ['BEGIN:VEVENT',f'UID:schoolflow-{e["id"]}@schoolflow.local',
        f'DTSTART:{dt(e["event_date"],e["start_time"])}',
        f'DTEND:{dt(e["event_date"],e["end_time"])}',
        f'SUMMARY:{escape_ical(e["title"])}',
        f'LOCATION:{escape_ical(e["venue"])}',
        f'DESCRIPTION:{escape_ical(e["description"])}','END:VEVENT']
    lines.append('END:VCALENDAR'); return app.response_class('\r\n'.join(lines)+'\r\n',mimetype='text/calendar',headers={'Content-Disposition':'attachment; filename=schoolflow-calendar.ics'})

@app.get('/api/health')
def health(): return jsonify({'status':'ok','application':'SchoolFlow','database':'sqlite','timestamp':datetime.now().isoformat(timespec='seconds')})

MAX_DOCUMENT_TEXT=20000
MAX_OCR_PDF_PAGES=10

def configure_tesseract(pytesseract):
    engine=os.environ.get('TESSERACT_CMD') or shutil.which('tesseract')
    if not engine:
      for candidate in (
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
      ):
        if os.path.isfile(candidate):
          engine=candidate; break
    if engine:
      pytesseract.pytesseract.tesseract_cmd=engine

def recognize_document_image(image,pytesseract):
    try:
      return pytesseract.image_to_string(image)
    except pytesseract.TesseractNotFoundError as ex:
      raise RuntimeError('Tesseract executable was not found; set TESSERACT_CMD') from ex
    except pytesseract.TesseractError as ex:
      raise RuntimeError(f'Tesseract OCR failed; verify English language data is installed: {ex}') from ex

def extract_document_text(path, ext):
    if ext=='.txt':
      with open(path,'r',encoding='utf-8') as fh:
        return fh.read(MAX_DOCUMENT_TEXT),'Plain text'
    if ext in ('.png','.jpg','.jpeg'):
      import pytesseract
      from PIL import Image
      configure_tesseract(pytesseract)
      with Image.open(path) as image:
        return recognize_document_image(image,pytesseract)[:MAX_DOCUMENT_TEXT],'Image / OCR'
    if ext=='.pdf':
      import pypdf
      try:
        reader=pypdf.PdfReader(path)
      except pypdf.errors.PdfReadError as ex:
        raise ValueError(f'PDF extraction failed: {ex}') from ex
      extracted_parts=[]
      ocr_used=False
      has_selectable_text=False
      scanned_pages_beyond_limit=False
      pytesseract_module=None
      image_module=None
      for page_number,page in enumerate(reader.pages,start=1):
        page_text=page.extract_text() or ''
        if page_text.strip():
          has_selectable_text=True
          extracted_parts.append(f'[Page {page_number}]\n{page_text.strip()}')
          continue
        page_images=page.images
        if not page_images:
          continue
        if page_number>MAX_OCR_PDF_PAGES:
          scanned_pages_beyond_limit=True
          continue
        if pytesseract_module is None:
          import pytesseract as pytesseract_module
          from PIL import Image as image_module
          configure_tesseract(pytesseract_module)
        ocr_used=True
        image_text=[]
        for image_file in page_images:
          with image_module.open(io.BytesIO(image_file.data)) as image:
            page_ocr=recognize_document_image(image,pytesseract_module)
          if page_ocr.strip():
            image_text.append(page_ocr.strip())
        if image_text:
          extracted_parts.append(f'[Page {page_number} OCR]\n'+'\n'.join(image_text))
      if not extracted_parts:
        if scanned_pages_beyond_limit and not ocr_used:
          raise ValueError(f'Scanned PDF exceeds the {MAX_OCR_PDF_PAGES}-page OCR limit')
        if ocr_used:
          raise ValueError('OCR did not recognize text in embedded page images')
        raise ValueError('No selectable text or embedded page images were found for OCR')
      if scanned_pages_beyond_limit:
        extracted_parts.insert(0,f'[Scanned-page OCR is limited to the first {MAX_OCR_PDF_PAGES} pages]')
      document_type='PDF text + OCR' if ocr_used and has_selectable_text else 'Scanned PDF / OCR' if ocr_used else 'PDF text extraction'
      return '\n\n'.join(extracted_parts)[:MAX_DOCUMENT_TEXT],document_type
    return '','Supporting document'

@app.post('/api/events/<int:eid>/documents')
@login_required
def upload_event_document(eid):
    from werkzeug.utils import secure_filename
    import uuid
    if not has_role('Admin','Teacher','Department Head'):
      return jsonify({'error':'Not authorized'}),403
    if 'file' not in request.files: return jsonify({'error':'Choose a file to upload'}),400
    f=request.files['file']; original=secure_filename(f.filename or '')
    ext=os.path.splitext(original)[1].lower()
    if not original or ext not in ['.pdf','.png','.jpg','.jpeg','.txt']:
      return jsonify({'error':'Allowed formats: PDF, PNG, JPG, JPEG and TXT'}),400
    c=db(); event=event_for_user(c,eid)
    if not event: c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    if not f.filename or f.filename.strip()=='':
      c.close(); return jsonify({'error':'Choose a non-empty file'}),400
    f.stream.seek(0,os.SEEK_END)
    if f.stream.tell()==0:
      c.close(); return jsonify({'error':'The selected file is empty'}),400
    f.stream.seek(0)
    folder=os.path.join(BASE,'uploads'); os.makedirs(folder,exist_ok=True)
    stored=uuid.uuid4().hex+ext; path=os.path.join(folder,stored); f.save(path)
    try:
      extracted,doc_type=extract_document_text(path,ext)
    except ImportError:
      os.remove(path); c.close()
      if ext=='.pdf':
        return jsonify({'error':'PDF text extraction requires pypdf. Scanned-PDF OCR also requires Pillow, pytesseract, Tesseract and English language data.'}),422
      if ext in ('.png','.jpg','.jpeg'):
        return jsonify({'error':'Image OCR requires Pillow, pytesseract, Tesseract and English language data.'}),422
      return jsonify({'error':'Required document-processing dependency is not installed'}),422
    except (OSError,UnicodeDecodeError,ValueError,RuntimeError) as ex:
      os.remove(path); c.close()
      return jsonify({'error':f'Document extraction failed: {ex}'}),422
    c.execute('INSERT INTO event_documents(event_id,uploader_id,filename,stored_name,extracted_text,document_type,created_at) VALUES(?,?,?,?,?,?,?)',(eid,session['uid'],original,stored,extracted,doc_type,datetime.now().isoformat(timespec='seconds')))
    did=c.execute('SELECT last_insert_rowid()').fetchone()[0]; c.commit(); c.close()
    log(session['name'],'DOCUMENT_UPLOADED',f'{original} for event {eid}')
    return jsonify({'ok':True,'id':did,'document_type':doc_type,'review_status':'Pending review','extracted_text':extracted[:4000]})

@app.get('/api/events/<int:eid>/documents')
@login_required
def list_event_documents(eid):
    c=db()
    if not event_for_user(c,eid):
        c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    rows=c.execute('''SELECT d.id,d.filename,d.document_type,d.created_at,d.extracted_text,
        d.review_status,d.reviewed_at,u.name AS reviewer_name
        FROM event_documents d LEFT JOIN users u ON u.id=d.reviewed_by
        WHERE d.event_id=? ORDER BY d.id DESC''',(eid,)).fetchall()
    c.close(); return jsonify([dict(x) for x in rows])

@app.patch('/api/events/<int:eid>/documents/<int:did>/review')
@login_required
def review_event_document(eid,did):
    if not has_role('Admin','Teacher','Department Head'):
      return jsonify({'error':'Not authorized'}),403
    payload=request.get_json(silent=True)
    if not isinstance(payload,dict) or not isinstance(payload.get('extracted_text'),str):
      return jsonify({'error':'Reviewed text must be provided as a string'}),400
    reviewed_text=payload['extracted_text']
    if len(reviewed_text)>MAX_DOCUMENT_TEXT:
      return jsonify({'error':f'Reviewed text cannot exceed {MAX_DOCUMENT_TEXT} characters'}),400
    c=db()
    if not event_for_user(c,eid):
      c.close(); return jsonify({'error':'Event not found or not accessible'}),404
    document=c.execute('SELECT id FROM event_documents WHERE id=? AND event_id=?',(did,eid)).fetchone()
    if not document:
      c.close(); return jsonify({'error':'Document not found for this event'}),404
    reviewed_at=datetime.now().isoformat(timespec='seconds')
    c.execute('''UPDATE event_documents SET extracted_text=?,review_status='Reviewed',
        reviewed_by=?,reviewed_at=? WHERE id=? AND event_id=?''',
        (reviewed_text,session['uid'],reviewed_at,did,eid))
    c.commit(); c.close()
    log(session['name'],'DOCUMENT_TEXT_REVIEWED',f'Document {did} for event {eid}')
    return jsonify({'ok':True,'id':did,'review_status':'Reviewed','reviewed_at':reviewed_at})

if __name__=='__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG')=='1',host='127.0.0.1',port=5000)
