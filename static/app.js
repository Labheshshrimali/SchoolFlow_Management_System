let DATA = null;
let CURRENT = 'overview';
const $ = id => document.getElementById(id);
const money = value => '₹' + Number(value || 0).toLocaleString('en-IN', { maximumFractionDigits: 2 });
const fmtDate = value => value ? new Date(value + 'T00:00:00').toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : '—';

async function api(url, method = 'GET', body) {
  const response = await fetch(url, {
    method,
    headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[character]));
}

function toast(message) {
  $('toast').textContent = message;
  $('toast').classList.add('show');
  window.setTimeout(() => $('toast').classList.remove('show'), 2800);
}

function fillEventSelect(id, placeholder) {
  const select = $(id);
  if (!select) return;
  const previous = select.value;
  const options = DATA.events.map(event => `<option value="${event.id}">${esc(event.title)}</option>`).join('');
  select.innerHTML = `${placeholder ? '<option value="">Select an event</option>' : ''}${options}`;
  if ([...select.options].some(option => option.value === previous)) select.value = previous;
}

function fillSelects() {
  ['expenseEvent', 'resourceEvent', 'taskEvent', 'documentEvent', 'feedbackEvent',
    'feedbackSummaryEvent', 'registrationEvent'].forEach(id => fillEventSelect(id, id !== 'registrationEvent'));
  $('evVenue').innerHTML = DATA.venues.filter(venue => venue.available)
    .map(venue => `<option value="${venue.id}">${esc(venue.name)} · ${venue.capacity} seats</option>`).join('');
  $('resourceChoice').innerHTML = DATA.resources.map(resource =>
    `<option value="${resource.id}">${esc(resource.name)} · ${resource.available_today} available today</option>`).join('');
  $('taskAssignee').innerHTML = '<option value="">Unassigned</option>' + DATA.users
    .map(user => `<option value="${user.id}">${esc(user.name)} · ${esc(user.role)}</option>`).join('');
  if (DATA.user.role === 'Student') {
    $('registrationEvent').innerHTML = '<option value="">Choose an event</option>' +
      DATA.events.map(event => `<option value="${event.id}">${esc(event.title)}</option>`).join('');
  }
}

function setRoleVisibility() {
  const role = DATA.user.role;
  const student = role === 'Student';
  const coordinator = ['Admin', 'Teacher', 'Department Head'].includes(role);
  const reviewer = ['Admin', 'Principal', 'Department Head'].includes(role);
  document.querySelectorAll('.nav-item').forEach(button => {
    const view = button.dataset.view;
    const hide = (view === 'approvals' && !reviewer) ||
      (view === 'tasks' && student) ||
      (view === 'budget' && student) ||
      (view === 'documents' && student) ||
      (view === 'resources' && student) ||
      (view === 'venues' && student) ||
      (view === 'analytics' && student) ||
      (view === 'reports' && student);
    button.classList.toggle('hidden', hide);
  });
  $('newEventBtn').classList.toggle('hidden', !coordinator);
  $('addVenueBtn').classList.toggle('hidden', role !== 'Admin');
  $('addResourceBtn').classList.toggle('hidden', role !== 'Admin');
  $('resourceForm').classList.toggle('hidden', !coordinator);
  $('taskForm').classList.toggle('hidden', !coordinator);
  $('expenseForm').classList.toggle('hidden', !coordinator);
  $('documentForm').classList.toggle('hidden', !coordinator);
  $('feedbackForm').classList.toggle('hidden', !student);
  $('feedbackSummaryEvent').closest('.panel').classList.toggle('hidden', student);
  $('statBudget').closest('.stat-card').classList.toggle('hidden', student);
  document.querySelectorAll('.budget-column').forEach(element => element.classList.toggle('hidden', student));
  $('view-registrations').querySelector('.inline-controls').classList.toggle('hidden', student);
  $('participantExport').classList.toggle('hidden', student);
}

async function load() {
  try {
    DATA = await api('/api/data');
    DATA.resources = DATA.user.role === 'Student' ? [] : await api('/api/resources');
    setRoleVisibility();
    fillSelects();
    render();
  } catch (error) {
    toast(error.message);
  }
}

function render() {
  const { user, counts } = DATA;
  $('profileName').textContent = user.name;
  $('profileRole').textContent = user.role;
  $('avatar').textContent = user.name.slice(0, 1).toUpperCase();
  $('statTotal').textContent = counts.total;
  $('statPending').textContent = counts.pending;
  $('statApproved').textContent = counts.approved;
  $('statBudget').textContent = money(counts.budget);
  $('pendingDot').style.display = counts.pending ? 'block' : 'none';
  $('notificationDot').style.display = DATA.notifications.some(notification => !notification.read) ? 'block' : 'none';
  $('upcomingList').innerHTML = DATA.events.filter(event => event.status === 'Approved').slice(0, 5)
    .map(eventRow).join('') || '<p class="muted">No approved events yet.</p>';
  renderEvents(DATA.events);
  renderApprovals();
  renderBudget();
  renderNotifications();
  renderAudit();
  renderCalendar();
  renderVenues();
  renderResources();
  renderTasks();
  renderMyRegistrations();
  renderAnalytics();
  if (CURRENT === 'registrations' && user.role === 'Student') renderRegistrations();
}

function eventRow(event) {
  const date = new Date(event.event_date + 'T00:00:00');
  return `<div class="event-row"><div class="date-chip"><b>${date.getDate()}</b><small>${date.toLocaleString('en', { month: 'short' })}</small></div>
    <div class="event-info"><b>${esc(event.title)}</b><small>${esc(event.venue || '—')} · ${esc(event.start_time)} · ${esc(event.category)}</small></div>
    <span class="status ${esc(event.status)}">${esc(event.status)}</span></div>`;
}

function renderEvents(events) {
  $('eventsTable').innerHTML = events.map(event => {
    const action = DATA.user.role === 'Student' && event.status === 'Approved'
      ? `<button class="table-action" data-register="${event.id}">Register</button>`
      : `<button class="table-action" data-detail="${event.id}">Details</button>`;
    return `<tr><td>${esc(event.title)}<br><small>${esc(event.department || '')}</small></td>
      <td>${fmtDate(event.event_date)}<br><small>${esc(event.start_time)}–${esc(event.end_time)}</small></td>
      <td>${esc(event.venue || '—')}</td><td>${event.registered || 0} / ${event.attendees}</td>
      <td class="budget-column ${DATA.user.role === 'Student' ? 'hidden' : ''}">${DATA.user.role === 'Student' ? '—' : money(event.budget)}</td><td><span class="status ${esc(event.status)}">${esc(event.status)}</span></td><td>${action}</td></tr>`;
  }).join('') || '<tr><td colspan="7" class="empty-cell">No events match your access or filters.</td></tr>';
  $('eventCount').textContent = `${events.length} record${events.length === 1 ? '' : 's'}`;
}

async function renderApprovals() {
  const role = DATA.user.role;
  const pending = DATA.events.filter(event => event.status === 'Pending');
  $('approvalCount').textContent = pending.length;
  const results = await Promise.all(pending.map(async event => {
    try {
      const steps = await api(`/api/approvals/${event.id}`);
      const current = steps.find(step => step.status === 'Pending');
      const mayDecide = current && (role === 'Admin' ||
        (role === current.approver_role && (role !== 'Department Head' || DATA.user.department === event.department)));
      const date = new Date(event.event_date + 'T00:00:00');
      return `<div class="approval-card"><div class="date-chip"><b>${date.getDate()}</b><small>${date.toLocaleString('en', { month: 'short' })}</small></div>
        <div class="event-info"><b>${esc(event.title)}</b><small>${esc(event.department)} · ${esc(event.venue)} · Stage ${current ? current.step_no : '—'} of 2</small>
        <div class="approval-timeline">${steps.map(step => `<span class="timeline-step ${esc(step.status.toLowerCase())}">${esc(step.approver_role)}: ${esc(step.status)}</span>`).join('')}</div></div>
        <div class="approval-actions">${mayDecide ? `<button class="reject-btn" data-decision="${event.id}" data-status="Rejected">Reject</button><button class="approve-btn" data-decision="${event.id}" data-status="Approved">Approve stage ${current.step_no}</button>` : '<span class="status Pending">Awaiting next reviewer</span>'}</div></div>`;
    } catch (error) {
      return `<div class="approval-card"><div class="event-info"><b>${esc(event.title)}</b><small>${esc(error.message)}</small></div></div>`;
    }
  }));
  $('approvalList').innerHTML = results.join('') || '<div class="panel"><p class="muted">No pending requests in your role scope.</p></div>';
}

function renderBudget() {
  const planned = DATA.events.reduce((sum, event) => sum + Number(event.budget || 0), 0);
  const actual = DATA.expenses.reduce((sum, expense) => sum + Number(expense.amount || 0), 0);
  $('budgetPlanned').textContent = money(planned);
  $('budgetActual').textContent = money(actual);
  $('budgetRemaining').textContent = money(planned - actual);
  $('expenseList').innerHTML = DATA.expenses.map(expense => `<div class="expense-row"><div><b>${esc(expense.item)}</b>
    <small>${esc(expense.event_title)} · ${fmtDate(String(expense.created_at).slice(0, 10))} · ${esc(expense.category || 'Other')}</small></div>
    <strong>${money(expense.amount)}</strong></div>`).join('') || '<p class="muted">No expenses recorded in your scope.</p>';
}

function renderNotifications() {
  $('notificationList').innerHTML = DATA.notifications.map(notification => `<div class="notification">${esc(notification.message)}
    <br><small>${esc(notification.created_at.replace('T', ' '))}</small></div>`).join('') || '<p class="muted">No notifications yet.</p>';
}

function renderAudit() {
  $('auditList').innerHTML = DATA.audit.map(entry => `<div class="audit-row"><i class="audit-dot"></i><div>
    <b>${esc(entry.action.replaceAll('_', ' '))}</b><p>${esc(entry.detail)} · ${esc(entry.actor)}</p>
    <small>${esc(entry.created_at.replace('T', ' '))}</small></div></div>`).join('') ||
    '<p class="muted">Audit records are shown to authorized staff.</p>';
}

function renderCalendar() {
  const now = new Date();
  const year = now.getFullYear();
  const month = now.getMonth();
  const firstDay = new Date(year, month, 1).getDay();
  const days = new Date(year, month + 1, 0).getDate();
  let html = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
    .map(day => `<div class="calendar-day head">${day}</div>`).join('');
  for (let index = 0; index < firstDay; index++) html += '<div class="calendar-day"></div>';
  for (let day = 1; day <= days; day++) {
    const date = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
    const matches = DATA.events.filter(event => event.event_date === date);
    html += `<div class="calendar-day ${day === now.getDate() ? 'today' : ''}">${day}${matches.map(event =>
      `<span class="cal-event" title="${esc(event.title)}">${esc(event.title)}</span>`).join('')}</div>`;
  }
  $('calendarGrid').innerHTML = html;
}

function renderVenues() {
  $('venueList').innerHTML = DATA.venues.map(venue => `<article class="resource-card"><div class="resource-card-top"><b>${esc(venue.name)}</b>
    <span class="status ${venue.available ? 'Approved' : 'Rejected'}">${venue.available ? 'Available' : 'Unavailable'}</span></div>
    <p>${esc(venue.building || venue.location || 'Campus')} · Capacity ${venue.capacity}</p>
    <small>${esc(venue.facilities || venue.description || 'Facilities not listed')} · ${venue.bookings || 0} event bookings</small></article>`).join('');
}

async function renderResources() {
  $('resourceList').innerHTML = DATA.resources.map(resource => `<article class="resource-card"><div class="resource-card-top"><b>${esc(resource.name)}</b>
    <span class="mini-badge">${resource.available_today} available today</span></div><p>${resource.quantity} items in stock</p><small>${esc(resource.notes || 'No notes')}</small></article>`).join('');
  if (DATA.user.role === 'Student') return;
  const eventIds = DATA.events.map(event => event.id);
  try {
    const groups = await Promise.all(eventIds.map(async id => {
      const requests = await api(`/api/events/${id}/resources`);
      return requests.map(request => ({ ...request, eventTitle: DATA.events.find(event => event.id === id)?.title }));
    }));
    const requests = groups.flat();
    $('resourceRequests').innerHTML = requests.map(request => `<div class="expense-row"><div><b>${esc(request.resource_name)} × ${request.quantity}</b>
      <small>${esc(request.eventTitle)} · ${esc(request.status)}</small></div>
      ${['Admin', 'Department Head'].includes(DATA.user.role) && request.status === 'Requested'
        ? `<div class="approval-actions"><button class="reject-btn" data-resource-status="${request.id}" data-status="Rejected">Reject</button><button class="approve-btn" data-resource-status="${request.id}" data-status="Approved">Approve</button></div>`
        : request.status === 'Approved' && ['Admin', 'Department Head'].includes(DATA.user.role)
          ? `<button class="table-action" data-resource-status="${request.id}" data-status="Returned">Mark returned</button>` : ''}</div>`).join('') ||
      '<p class="muted">No resource requests yet.</p>';
  } catch (error) {
    $('resourceRequests').textContent = error.message;
    toast(error.message);
  }
}

function renderTasks() {
  $('taskList').innerHTML = DATA.tasks.map(task => `<div class="task-row"><div><b>${esc(task.title)}</b>
    <small>${esc(task.event_title)} · ${esc(task.assignee || 'Unassigned')} · ${esc(task.priority)} priority · Due ${fmtDate(task.due_date)}</small></div>
    <select data-task-status="${task.id}" aria-label="Task status"><option ${task.status === 'Open' ? 'selected' : ''}>Open</option>
      <option ${task.status === 'In Progress' ? 'selected' : ''}>In Progress</option><option ${task.status === 'Completed' ? 'selected' : ''}>Completed</option>
      <option ${task.status === 'Blocked' ? 'selected' : ''}>Blocked</option></select></div>`).join('') || '<p class="muted">No tasks in your event scope.</p>';
}

function renderMyRegistrations() {
  if (DATA.user.role !== 'Student') return;
  $('myRegistrations').innerHTML = '<h3 class="spaced">My event registrations</h3>' + (DATA.registrations.map(registration =>
    `<div class="event-row"><div class="event-info"><b>${esc(registration.event_title)}</b><small>${fmtDate(registration.event_date)} · ${esc(registration.status)}</small></div>
      ${registration.status === 'Registered' ? `<button class="reject-btn" data-cancel-registration="${registration.event_id}">Cancel registration</button>` : ''}</div>`).join('') ||
    '<p class="muted">You have not registered for an event.</p>');
}

async function renderAnalytics() {
  if (DATA.user.role === 'Student') return;
  try {
    const analytics = await api('/api/analytics');
    $('monthChart').innerHTML = analytics.monthly.map(item => bar(item.month, item.total, maxTotal(analytics.monthly))).join('');
    $('categoryChart').innerHTML = analytics.categories.map(item => bar(item.category, item.total, maxTotal(analytics.categories))).join('');
    $('budgetAnalytics').innerHTML = analytics.budgets.map(item => `<div class="analytics-row"><div><b>${esc(item.title)}</b>
      <small>${money(item.actual)} spent of ${money(item.budget)}</small></div><div class="progress-track"><i style="width:${Math.min(Number(item.utilization), 100)}%"></i></div>
      <strong>${item.utilization}%</strong></div>`).join('') || '<p class="muted">No budget data.</p>';
  } catch (error) {
    $('budgetAnalytics').textContent = error.message;
  }
}

function maxTotal(items) {
  return Math.max(1, ...items.map(item => Number(item.total)));
}

function bar(label, total, max) {
  return `<div class="bar-item"><div class="bar-label"><span>${esc(label)}</span><b>${total}</b></div>
    <div class="progress-track"><i style="width:${Math.max(3, total / max * 100)}%"></i></div></div>`;
}

function showView(view) {
  CURRENT = view;
  document.querySelectorAll('.view').forEach(section => section.classList.add('hidden'));
  $(`view-${view}`).classList.remove('hidden');
  document.querySelectorAll('.nav-item').forEach(button => button.classList.toggle('active', button.dataset.view === view));
  const titles = {
    overview: ['Campus overview', 'Overview', 'A live view of event operations.'],
    events: ['Event management', 'Events', 'Browse, search and manage campus events.'],
    approvals: ['Approval centre', 'Approvals', 'Sequential reviews with a recorded decision history.'],
    calendar: ['Campus calendar', 'Calendar', 'A shared view of scheduled campus activity.'],
    venues: ['Venue directory', 'Venues', 'View venue capacity, facilities and booking activity.'],
    resources: ['Resource inventory', 'Resources', 'Check stock and track event equipment requests.'],
    registrations: ['Participants', 'Registrations', 'Manage registration lists and attendance.'],
    tasks: ['Team coordination', 'Tasks', 'Assign event preparation work and track progress.'],
    budget: ['Budget overview', 'Budget & expenses', 'Compare proposed budgets with recorded expenses.'],
    documents: ['Event files', 'Documents', 'Upload supporting files and review extracted text.'],
    feedback: ['Event feedback', 'Feedback', 'Collect student feedback and review ratings.'],
    analytics: ['Operations insights', 'Analytics', 'Review the event, venue and budget data.'],
    reports: ['Reports & audit', 'Reports', 'Export reports and review traceable system actions.']
  };
  $('pageTitle').textContent = titles[view][0];
  $('pageCrumb').textContent = titles[view][1];
  $('pageSub').textContent = titles[view][2];
  if (view === 'registrations' && DATA.user.role !== 'Student') renderRegistrations();
}

async function renderRegistrations() {
  const id = $('registrationEvent').value;
  if (!id) {
    $('registrationsTable').innerHTML = '<tr><td colspan="5" class="empty-cell">Choose an event to view participants.</td></tr>';
    return;
  }
  $('participantExport').href = `/api/events/${id}/registrations.csv`;
  try {
    const participants = await api(`/api/events/${id}/registrations`);
    $('registrationsTable').innerHTML = participants.map(person => `<tr><td>${esc(person.name)}</td><td>${esc(person.email)}</td>
      <td>${esc(person.department || '')}</td><td>${esc(person.status)}</td><td><select data-registration-status="${person.id}">
        ${['Registered', 'Attended', 'Not Attended', 'Cancelled'].map(status => `<option ${status === person.status ? 'selected' : ''}>${status}</option>`).join('')}</select></td></tr>`).join('') ||
      '<tr><td colspan="5" class="empty-cell">No registrations for this event.</td></tr>';
  } catch (error) {
    $('registrationsTable').innerHTML = `<tr><td colspan="5" class="empty-cell">${esc(error.message)}</td></tr>`;
  }
}

async function showEventDetail(id) {
  const event = DATA.events.find(item => item.id === Number(id));
  if (!event) return;
  $('detailTitle').textContent = event.title;
  $('detailBody').innerHTML = `<p>${esc(event.description || 'No description supplied.')}</p>
    <p class="muted">${fmtDate(event.event_date)} · ${esc(event.start_time)}–${esc(event.end_time)} · ${esc(event.venue)}</p>
    <p><b>Status:</b> <span class="status ${esc(event.status)}">${esc(event.status)}</span></p>
    <p><b>Expected participants:</b> ${event.attendees} &nbsp; <b>Registrations:</b> ${event.registered || 0}</p>
    <p><b>Proposed budget:</b> ${money(event.budget)}</p><div id="approvalHistory" class="audit-list">Loading approval history…</div>`;
  $('detailDialog').classList.remove('hidden');
  try {
    const steps = await api(`/api/approvals/${id}`);
    $('approvalHistory').innerHTML = '<h3>Approval history</h3>' + steps.map(step => `<div class="audit-row"><i class="audit-dot"></i><div>
      <b>Stage ${step.step_no}: ${esc(step.approver_role)} — ${esc(step.status)}</b>
      <p>${esc(step.approver_name || 'Awaiting reviewer')} · ${esc(step.comments || 'No comment')}</p>
      <small>${esc(step.decided_at || 'Not yet decided')}</small></div></div>`).join('');
  } catch (error) {
    $('approvalHistory').textContent = error.message;
  }
}

async function decide(eventId, status) {
  const comments = window.prompt(`${status} this event. Add an optional comment:`, '') ?? null;
  if (comments === null) return;
  try {
    await api(`/api/events/${eventId}/approve-step`, 'POST', { status, comments });
    toast(`Approval stage ${status.toLowerCase()}`);
    await load();
  } catch (error) { toast(error.message); }
}

async function loadDocuments() {
  const eventId = $('documentEvent').value;
  if (!eventId) return toast('Select an event first.');
  try {
    const docs = await api(`/api/events/${eventId}/documents`);
    $('documentList').innerHTML = docs.map(doc => `<article class="document-card"><b>${esc(doc.filename)}</b>
      <small>${esc(doc.document_type)} · ${fmtDate(String(doc.created_at).slice(0, 10))} · ${esc(doc.review_status || 'Pending review')}</small>
      <label class="stack-form spaced">Review or correct extracted text<textarea data-reviewed-text="${doc.id}" rows="6" maxlength="20000">${esc(doc.extracted_text || '')}</textarea></label>
      <div class="inline-controls spaced"><small>${doc.reviewer_name ? `Reviewed by ${esc(doc.reviewer_name)} · ${fmtDate(String(doc.reviewed_at || '').slice(0, 10))}` : 'OCR output may contain errors; verify against the original file.'}</small>
      <button class="secondary" data-review-document="${doc.id}">Save and mark reviewed</button></div></article>`).join('') || '<p class="muted">No documents uploaded for this event.</p>';
  } catch (error) { toast(error.message); }
}

async function loadFeedback() {
  const eventId = $('feedbackSummaryEvent').value;
  if (!eventId) return toast('Select an event first.');
  try {
    const result = await api(`/api/events/${eventId}/feedback`);
    $('feedbackSummary').innerHTML = `<p class="feedback-score">${result.average_rating ?? '—'} <small>/ 5 average</small></p>` +
      (result.responses.map(response => `<div class="notification"><b>${response.rating} / 5</b> — ${esc(response.comments || 'No comment')}
        <br><small>${fmtDate(String(response.created_at).slice(0, 10))}</small></div>`).join('') || '<p class="muted">No feedback submitted.</p>');
  } catch (error) { toast(error.message); }
}

document.querySelectorAll('.nav-item').forEach(button => button.addEventListener('click', () => showView(button.dataset.view)));
document.querySelectorAll('[data-goto]').forEach(button => button.addEventListener('click', () => showView(button.dataset.goto)));
$('newEventBtn').addEventListener('click', () => {
  $('formError').textContent = '';
  $('modal').classList.remove('hidden');
});
document.querySelectorAll('[data-close-modal]').forEach(button => button.addEventListener('click', () => $('modal').classList.add('hidden')));
document.querySelectorAll('[data-close-detail]').forEach(button => button.addEventListener('click', () => $('detailDialog').classList.add('hidden')));

$('eventForm').addEventListener('submit', async event => {
  event.preventDefault();
  const payload = {
    title: $('evTitle').value, category: $('evCategory').value, venue_id: $('evVenue').value,
    event_date: $('evDate').value, start_time: $('evStart').value, end_time: $('evEnd').value,
    attendees: $('evAttendees').value, budget: $('evBudget').value, objectives: $('evObjectives').value,
    description: $('evDescription').value
  };
  try {
    await api('/api/events', 'POST', payload);
    $('modal').classList.add('hidden');
    event.target.reset();
    toast('Event submitted for Department Head review');
    await load();
    showView('events');
  } catch (error) { $('formError').textContent = error.message; }
});

$('eventsTable').addEventListener('click', async event => {
  const detail = event.target.closest('[data-detail]');
  const register = event.target.closest('[data-register]');
  if (detail) showEventDetail(detail.dataset.detail);
  if (register) {
    try {
      await api(`/api/events/${register.dataset.register}/register`, 'POST', {});
      toast('Registration successful');
      await load();
    } catch (error) { toast(error.message); }
  }
});

$('approvalList').addEventListener('click', event => {
  const button = event.target.closest('[data-decision]');
  if (button) decide(button.dataset.decision, button.dataset.status);
});

$('eventSearch').addEventListener('input', filterEvents);
$('eventFilter').addEventListener('change', filterEvents);
function filterEvents() {
  const search = $('eventSearch').value.toLowerCase();
  const status = $('eventFilter').value;
  renderEvents(DATA.events.filter(event => (status === 'All' || event.status === status) &&
    [event.title, event.department, event.venue].join(' ').toLowerCase().includes(search)));
}

$('expenseForm').addEventListener('submit', async event => {
  event.preventDefault();
  try {
    await api('/api/expenses', 'POST', {
      event_id: $('expenseEvent').value, item: $('expenseItem').value, category: $('expenseCategory').value,
      amount: $('expenseAmount').value, notes: $('expenseNotes').value
    });
    event.target.reset(); toast('Expense recorded'); await load();
  } catch (error) { toast(error.message); }
});

$('taskForm').addEventListener('submit', async event => {
  event.preventDefault();
  try {
    await api('/api/tasks', 'POST', {
      event_id: $('taskEvent').value, title: $('taskTitle').value, description: $('taskDescription').value,
      assigned_to: $('taskAssignee').value || null, priority: $('taskPriority').value, due_date: $('taskDue').value || null
    });
    event.target.reset(); toast('Task created'); await load();
  } catch (error) { toast(error.message); }
});

$('taskList').addEventListener('change', async event => {
  const select = event.target.closest('[data-task-status]');
  if (!select) return;
  try { await api(`/api/tasks/${select.dataset.taskStatus}`, 'PATCH', { status: select.value }); toast('Task updated'); await load(); }
  catch (error) { toast(error.message); }
});

$('resourceForm').addEventListener('submit', async event => {
  event.preventDefault();
  try {
    await api(`/api/events/${$('resourceEvent').value}/resource-request`, 'POST', {
      resource_id: $('resourceChoice').value, quantity: $('resourceQuantity').value
    });
    event.target.reset(); toast('Resource request submitted'); await load();
  } catch (error) { toast(error.message); }
});

$('resourceRequests').addEventListener('click', async event => {
  const button = event.target.closest('[data-resource-status]');
  if (!button) return;
  try {
    await api(`/api/resource-requests/${button.dataset.resourceStatus}`, 'PATCH', { status: button.dataset.status });
    toast(`Resource request ${button.dataset.status.toLowerCase()}`); await load();
  } catch (error) { toast(error.message); }
});

$('addVenueBtn').addEventListener('click', async () => {
  const name = window.prompt('Venue name');
  if (!name) return;
  const capacity = window.prompt('Venue capacity', '100');
  if (!capacity) return;
  try {
    await api('/api/venues', 'POST', { name, capacity, location: window.prompt('Building / location', '') || '' });
    toast('Venue added'); await load();
  } catch (error) { toast(error.message); }
});

$('addResourceBtn').addEventListener('click', async () => {
  const name = window.prompt('Resource name');
  if (!name) return;
  const quantity = window.prompt('Quantity in inventory', '1');
  if (!quantity) return;
  try {
    await api('/api/resources', 'POST', { name, quantity });
    toast('Resource added'); await load();
  } catch (error) { toast(error.message); }
});

$('registrationEvent').addEventListener('change', renderRegistrations);
$('registrationsTable').addEventListener('change', async event => {
  const select = event.target.closest('[data-registration-status]');
  if (!select) return;
  try {
    await api(`/api/registrations/${select.dataset.registrationStatus}`, 'PATCH', { status: select.value });
    toast('Attendance status updated'); await renderRegistrations();
  } catch (error) { toast(error.message); }
});

$('myRegistrations').addEventListener('click', async event => {
  const button = event.target.closest('[data-cancel-registration]');
  if (!button) return;
  try { await api(`/api/events/${button.dataset.cancelRegistration}/register`, 'DELETE'); toast('Registration cancelled'); await load(); }
  catch (error) { toast(error.message); }
});

$('documentForm').addEventListener('submit', async event => {
  event.preventDefault();
  const eventId = $('documentEvent').value;
  const file = $('documentFile').files[0];
  if (!file) return toast('Choose a file to upload.');
  const form = new FormData(); form.append('file', file);
  try {
    const response = await fetch(`/api/events/${eventId}/documents`, { method: 'POST', body: form });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || `Upload failed (${response.status})`);
    toast(result.document_type);
    await loadDocuments();
  } catch (error) { toast(error.message); }
});
$('documentList').addEventListener('click', async event => {
  const button = event.target.closest('[data-review-document]');
  if (!button) return;
  const eventId = $('documentEvent').value;
  const documentId = button.dataset.reviewDocument;
  const editor = $('documentList').querySelector(`[data-reviewed-text="${documentId}"]`);
  if (!eventId || !editor) return toast('Reload the document list and try again.');
  try {
    await api(`/api/events/${eventId}/documents/${documentId}/review`, 'PATCH', {
      extracted_text: editor.value
    });
    toast('Corrected text saved and marked reviewed');
    await loadDocuments();
  } catch (error) { toast(error.message); }
});
$('loadDocumentsBtn').addEventListener('click', loadDocuments);

$('feedbackForm').addEventListener('submit', async event => {
  event.preventDefault();
  try {
    await api(`/api/events/${$('feedbackEvent').value}/feedback`, 'POST', {
      rating: $('feedbackRating').value, comments: $('feedbackComments').value
    });
    event.target.reset(); toast('Thank you for sharing your feedback');
  } catch (error) { toast(error.message); }
});
$('loadFeedbackBtn').addEventListener('click', loadFeedback);
$('feedbackSummaryEvent').addEventListener('change', loadFeedback);

$('notifBtn').addEventListener('click', () => $('notificationDrawer').classList.toggle('hidden'));
$('closeNotifications').addEventListener('click', async () => {
  $('notificationDrawer').classList.add('hidden');
  try { await api('/api/notifications/read', 'POST', {}); await load(); }
  catch (error) { toast(error.message); }
});
$('logout').addEventListener('click', async () => {
  try { await api('/api/logout', 'POST', {}); location.href = '/'; }
  catch (error) { toast(error.message); }
});

load();
