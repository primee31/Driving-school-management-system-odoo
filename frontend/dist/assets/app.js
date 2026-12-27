// FirstGear Driving School Management System — Main SPA Controller
const API_BASE = '/api/v1';

const state = {
  token: localStorage.getItem('fg_token') || null,
  user: null,
  route: 'dashboard',
  unreadCount: 0,
  courses: [],
};

// ---------------- Utilities ----------------
function esc(val) {
  return String(val ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function todayStr() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function toast(msg, type = 'ok') {
  const root = document.getElementById('toast-root');
  const el = document.createElement('div');
  el.className = `toast ${type === 'error' ? 'error' : type === 'warn' ? 'warn' : ''}`;
  el.textContent = msg;
  root.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (state.token) headers['Authorization'] = `Bearer ${state.token}`;
  let body = opts.body;
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }
  const res = await fetch(`${API_BASE}${path}`, { ...opts, headers, body });
  if (res.status === 401 && !path.includes('/auth/login')) {
    logout();
    throw new Error('Session expired. Please sign in again.');
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (Array.isArray(err.detail)) {
        detail = err.detail
          .map(e => String(e.msg || '').replace(/^Value error,\s*/i, ''))
          .filter(Boolean)
          .join(' • ') || detail;
      } else {
        detail = err.detail || detail;
      }
    } catch { }
    toast(detail, 'error');
    throw new Error(detail);
  }
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) return res.json();
  return res.text();
}

function formToObj(formId) {
  const form = document.getElementById(formId);
  const fd = new FormData(form);
  const obj = {};
  for (const [k, v] of fd.entries()) obj[k] = v;
  return obj;
}

function openModal(title, bodyHtml, onSubmit = null, submitLabel = 'Save', wide = false) {
  const root = document.getElementById('modal-root');
  root.innerHTML = `
    <div class="modal-backdrop" id="active-backdrop">
      <div class="modal ${wide ? 'wide' : ''}">
        <div class="modal-head">
          <h3>${esc(title)}</h3>
          <button class="close-btn" onclick="closeModal()">&times;</button>
        </div>
        <div class="modal-body">${bodyHtml}</div>
        <div class="modal-foot">
          <button class="btn btn-outline" onclick="closeModal()">Cancel</button>
          ${onSubmit ? `<button class="btn btn-emerald" id="modal-submit-btn">${esc(submitLabel)}</button>` : ''}
        </div>
      </div>
    </div>
  `;
  if (onSubmit) {
    document.getElementById('modal-submit-btn').onclick = async () => {
      const btn = document.getElementById('modal-submit-btn');
      btn.disabled = true;
      try {
        await onSubmit();
      } catch (e) {
        console.error(e);
      } finally {
        if (document.body.contains(btn)) btn.disabled = false;
      }
    };
  }
}

function closeModal() {
  document.getElementById('modal-root').innerHTML = '';
}

function confirmDialog(title, msg, onConfirm, danger = false) {
  openModal(title, `<p style="font-size:14px;color:#334155;line-height:1.6;">${msg}</p>`, async () => {
    await onConfirm();
    closeModal();
  }, danger ? 'Confirm' : 'Proceed');
}

async function logout() {
  const tok = state.token;
  localStorage.removeItem('fg_token');
  state.token = null;
  state.user = null;
  if (window._quizTimer) clearInterval(window._quizTimer);
  if (tok) {
    try {
      await fetch(`${API_BASE}/auth/logout`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${tok}` },
      });
    } catch {}
  }
  history.replaceState(null, '', '/login');
  renderAuth('login');
}

// ---------------- Auth Views (delegates to Secure Landing Gate) ----------------
function renderAuth(mode = 'login') {
  if (window.FG_LANDING) {
    window.FG_LANDING.render(mode, window.location.pathname === '/login');
  }
}

async function doLogin(email, password) {
  const res = await api('/auth/login', { method: 'POST', body: { email, password } });
  state.token = res.access_token;
  state.user = res.user;
  localStorage.setItem('fg_token', state.token);
  state.route = 'dashboard';
  history.replaceState(null, '', '/dashboard');
  toast(`Welcome back, ${res.user.full_name}!`);
  if (res.user.password_policy_update_required) {
    toast('Security notice: Please update your password in Account & Password to meet our stronger password policy.', 'warn');
  }
  await bootShell();
}

// ---------------- Shell & Navigation ----------------
function navItemsForRole(role) {
  const all = [
    { id: 'dashboard', label: 'Dashboard', icon: 'dashboard', roles: ['admin', 'staff', 'instructor', 'learner', 'parent'], sec: 'Overview' },
    { id: 'enquiries', label: 'Enquiries & Trials', icon: 'inbox', roles: ['admin', 'staff'], sec: 'Admissions' },
    { id: 'learners', label: 'Learners & Docs', icon: 'users', roles: ['admin', 'staff', 'instructor'], sec: 'Admissions' },
    { id: 'courses', label: 'Courses & Fees', icon: 'book', roles: ['admin', 'staff', 'learner'], sec: 'Admissions' },
    { id: 'scheduling', label: 'Lesson Schedule', icon: 'calendar', roles: ['admin', 'staff', 'instructor', 'learner'], sec: 'Training' },
    { id: 'progress', label: 'Progress Tracking', icon: 'trend', roles: ['admin', 'staff', 'instructor', 'learner', 'parent'], sec: 'Training' },
    { id: 'mock_tests', label: 'Theory & Mock Tests', icon: 'shield', roles: ['admin', 'staff', 'instructor', 'learner', 'parent'], sec: 'Training' },
    { id: 'licence', label: 'Licence & RTO', icon: 'award', roles: ['admin', 'staff', 'learner', 'parent'], sec: 'Operations' },
    { id: 'fleet', label: 'Fleet & Breakdowns', icon: 'car', roles: ['admin', 'staff', 'instructor'], sec: 'Operations' },
    { id: 'instructors', label: 'Instructors & Leave', icon: 'users', roles: ['admin', 'staff', 'instructor'], sec: 'Operations' },
    { id: 'finance', label: 'Fees, GST & Payouts', icon: 'wallet', roles: ['admin', 'staff', 'instructor', 'learner', 'parent'], sec: 'Finance' },
    { id: 'account', label: 'Account & Password', icon: 'settings', roles: ['admin', 'staff', 'instructor', 'learner', 'parent'], sec: 'Account' },
    { id: 'settings', label: 'System Settings', icon: 'settings', roles: ['admin'], sec: 'Admin' },
    { id: 'audit_logs', label: 'Audit & Security', icon: 'shield', roles: ['admin'], sec: 'Admin' },
  ];
  return all.filter(item => item.roles.includes(role));
}

async function bootShell() {
  if (window.FG_LANDING) window.FG_LANDING.cleanup();
  if (!state.user) {
    state.user = await api('/auth/me');
  }
  state.courses = await api('/courses');
  const notifs = await api('/notifications');
  state.unreadCount = notifs.filter(n => !n.is_read).length;

  const isCollapsed = localStorage.getItem('fg_sb_collapsed') === '1';
  const items = navItemsForRole(state.user.role);
  const grouped = {};
  for (const it of items) {
    (grouped[it.sec] = grouped[it.sec] || []).push(it);
  }
  const navHtml = Object.entries(grouped).map(([sec, list]) => `
    <div class="nav-section">${sec}</div>
    ${list.map(i => `<button class="nav-item" data-route="${i.id}" title="${i.label}" onclick="navigate('${i.id}')">${FG_ICONS[i.icon]}<span>${i.label}</span></button>`).join('')}
  `).join('');

  const initials = (state.user.full_name || 'U').split(' ').map(s => s[0]).slice(0, 2).join('').toUpperCase();
  document.getElementById('app').innerHTML = `
    <div class="app-shell">
      <div class="sidebar-backdrop" id="sb-backdrop" onclick="toggleSidebar(false)"></div>
      <aside class="sidebar ${isCollapsed ? 'collapsed' : ''}" id="sidebar">
        <div class="sidebar-header">
          <div class="sidebar-brand">
            <div class="brand-logo">${FG_ICONS.steering}</div>
            <div class="brand-text">FirstGear<small>Pune Driving School</small></div>
          </div>
        </div>
        <nav class="sidebar-nav">${navHtml}</nav>
        <div class="sidebar-footer">
          <div class="user-avatar">${initials}</div>
          <div class="user-meta"><strong>${esc(state.user.full_name)}</strong><span>${esc(state.user.role)}</span></div>
          <button class="icon-btn" title="Logout" onclick="logout()">${FG_ICONS.logout}</button>
        </div>
      </aside>
      <div class="main-area ${isCollapsed ? 'expanded' : ''}" id="main-area">
        <header class="topbar">
          <div class="topbar-left">
            <button class="menu-btn" onclick="toggleSidebar()">${FG_ICONS.menu}</button>
            <button class="collapse-btn" onclick="toggleCollapseSidebar()" title="Collapse / Expand sidebar">${FG_ICONS.menu}</button>
            <div class="topbar-title" id="topbar-title">Dashboard</div>
          </div>
          <div class="topbar-right">
            <span class="badge badge-navy">${esc(state.user.role.toUpperCase())}</span>
            <button class="icon-btn" onclick="openNotifications()" title="Notifications">
              ${FG_ICONS.bell}
              ${state.unreadCount > 0 ? `<span class="notif-dot" id="notif-badge">${state.unreadCount}</span>` : ''}
            </button>
          </div>
        </header>
        <main class="content" id="page-content"></main>
      </div>
    </div>
  `;
  navigate(state.route || 'dashboard');
}

function toggleCollapseSidebar() {
  const sb = document.getElementById('sidebar');
  const ma = document.getElementById('main-area');
  if (!sb || !ma) return;
  const next = !sb.classList.contains('collapsed');
  sb.classList.toggle('collapsed', next);
  ma.classList.toggle('expanded', next);
  localStorage.setItem('fg_sb_collapsed', next ? '1' : '0');
}

function toggleSidebar(force) {
  const sb = document.getElementById('sidebar');
  const bd = document.getElementById('sb-backdrop');
  const open = force !== undefined ? force : !sb.classList.contains('open');
  sb.classList.toggle('open', open);
  bd.classList.toggle('open', open);
}

async function navigate(route) {
  if (window._quizTimer) clearInterval(window._quizTimer);
  state.route = route;
  toggleSidebar(false);
  document.querySelectorAll('.nav-item').forEach(el => el.classList.toggle('active', el.dataset.route === route));
  const activeBtn = document.querySelector(`.nav-item[data-route="${route}"]`);
  document.getElementById('topbar-title').textContent = activeBtn ? activeBtn.innerText.trim() : 'FirstGear';
  const content = document.getElementById('page-content');
  content.innerHTML = '<div class="empty-state">Loading…</div>';

  try {
    switch (route) {
      case 'dashboard': await renderDashboard(content); break;
      case 'enquiries': await renderEnquiries(content); break;
      case 'learners': await renderLearners(content); break;
      case 'courses': await renderCourses(content); break;
      case 'scheduling': await renderScheduling(content); break;
      case 'progress': await renderProgress(content); break;
      case 'mock_tests': await FG_PAGES.renderMockTests(content); break;
      case 'licence': await FG_PAGES.renderLicence(content); break;
      case 'fleet': await FG_PAGES.renderFleet(content); break;
      case 'instructors': await renderInstructors(content); break;
      case 'finance': await FG_PAGES.renderFinance(content); break;
      case 'account': await renderAccountPassword(content); break;
      case 'settings': await FG_PAGES.renderSettings(content); break;
      case 'audit_logs': await FG_PAGES.renderAuditLogs(content); break;
      default: await renderDashboard(content);
    }
  } catch (e) {
    content.innerHTML = `<div class="alert-banner red">${esc(e.message || 'Unable to load view.')}</div>`;
  }
}

async function openNotifications() {
  const rows = await api('/notifications');
  openModal('Notifications & Alerts', rows.length ? rows.map(n => `
    <div style="padding:11px 13px;border-radius:8px;border:1px solid ${n.is_read ? '#e2e8f0' : '#a7f3d0'};background:${n.is_read ? '#f8fafc' : '#ecfdf5'};margin-bottom:9px;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong style="color:#0f2544;font-size:13px;">${esc(n.title)}</strong>
        <span class="badge ${n.notif_type === 'breakdown' ? 'badge-red' : n.notif_type === 'licence' ? 'badge-amber' : 'badge-navy'}">${esc(n.notif_type)}</span>
      </div>
      <div style="font-size:12.5px;color:#334155;margin-top:3px;">${esc(n.message)}</div>
    </div>`).join('') : '<div class="empty-state">All caught up! No notifications.</div>', async () => {
    await api('/notifications/read-all', { method: 'POST' });
    const b = document.getElementById('notif-badge');
    if (b) b.remove();
    toast('All notifications marked read.');
    closeModal();
  }, 'Mark All Read');
}

// ---------------- Role Dashboards ----------------
async function renderDashboard(container) {
  const role = state.user.role;
  if (role === 'admin' || role === 'staff') {
    const [dash, alerts, todays, allLessons] = await Promise.all([
      api('/analytics/dashboard'),
      api('/licence/alerts/expiring'),
      api(`/scheduling/lessons?scheduled_date=${todayStr()}`),
      api('/scheduling/lessons'),
    ]);
    const k = dash.kpis;
    const completedAtt = allLessons.filter(l => l.status === 'completed').length;
    const lateCancelAtt = allLessons.filter(l => l.status === 'late_cancelled').length;
    const totalAttDenom = completedAtt + lateCancelAtt;
    const attendanceRate = totalAttDenom > 0 ? Math.round((completedAtt / totalAttDenom) * 100) : 100;
    container.innerHTML = `
      <div class="page-head">
        <div><h2>${role === 'admin' ? 'Owner Analytics Dashboard' : 'Operations Dashboard'}</h2><p>FirstGear Driving School · Live snapshot for ${todayStr()}</p></div>
        <div class="btn-group no-print">
          <button class="btn btn-outline btn-sm" onclick="triggerReminders()">${FG_ICONS.bell} Send 24h Reminders</button>
          <button class="btn btn-outline btn-sm" onclick="window.print()">Print Report</button>
          <button class="btn btn-primary btn-sm" onclick="downloadCSVReport()">${FG_ICONS.download} Export CSV</button>
        </div>
      </div>
      ${alerts.length ? `<div class="alert-banner amber"><span><strong>${alerts.length} Learner's Licence(s) Expiring Soon!</strong> First alert: ${esc(alerts[0].learner_name)} (${alerts[0].days_remaining} days left).</span><button class="btn btn-outline btn-sm" onclick="navigate('licence')">View RTO Tracker</button></div>` : ''}
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-top"><span class="kpi-label">Total Learners</span><span class="kpi-icon">${FG_ICONS.users}</span></div><div class="kpi-val">${k.total_learners}</div><div class="kpi-sub">${k.active_learners} active · ${k.completed_courses} completed</div></div>
        <div class="kpi-card"><div class="kpi-top"><span class="kpi-label">Today's Revenue</span><span class="kpi-icon green">${FG_ICONS.wallet}</span></div><div class="kpi-val">₹${Math.round(k.revenue_today).toLocaleString('en-IN')}</div><div class="kpi-sub">Week ₹${Math.round(k.revenue_week).toLocaleString('en-IN')} · Month ₹${Math.round(k.revenue_month).toLocaleString('en-IN')}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span class="kpi-label">Outstanding Dues</span><span class="kpi-icon amber">${FG_ICONS.alert}</span></div><div class="kpi-val">₹${Math.round(k.outstanding_payments).toLocaleString('en-IN')}</div><div class="kpi-sub">Pending partial &amp; unpaid invoices</div></div>
        <div class="kpi-card"><div class="kpi-top"><span class="kpi-label">Today's Lessons</span><span class="kpi-icon">${FG_ICONS.calendar}</span></div><div class="kpi-val">${k.todays_lessons}</div><div class="kpi-sub">${k.available_vehicles}/${k.total_vehicles} vehicles · ${k.total_instructors} instructors</div></div>
        <div class="kpi-card"><div class="kpi-top"><span class="kpi-label">1st-Attempt Pass Rate</span><span class="kpi-icon green">${FG_ICONS.award}</span></div><div class="kpi-val">${k.first_attempt_pass_rate}%</div><div class="kpi-sub">RTO driving test success</div></div>
        <div class="kpi-card"><div class="kpi-top"><span class="kpi-label">Enquiry Conversion</span><span class="kpi-icon green">${FG_ICONS.trend}</span></div><div class="kpi-val">${k.enquiry_conversion_rate}%</div><div class="kpi-sub">${k.new_enquiries} open enquiries</div></div>
        <div class="kpi-card"><div class="kpi-top"><span class="kpi-label">Fleet &amp; Ops Expenses</span><span class="kpi-icon red">${FG_ICONS.car}</span></div><div class="kpi-val">₹${Math.round(k.total_expenses || k.total_vehicle_expenses).toLocaleString('en-IN')}</div><div class="kpi-sub">Net revenue: <strong style="color:${(k.net_revenue || 0) >= 0 ? '#059669' : '#dc2626'};">₹${Math.round(k.net_revenue || 0).toLocaleString('en-IN')}</strong></div></div>
        <div class="kpi-card"><div class="kpi-top"><span class="kpi-label">Attendance Rate</span><span class="kpi-icon green">${FG_ICONS.check}</span></div><div class="kpi-val">${attendanceRate}%</div><div class="kpi-sub">${completedAtt} attended · ${lateCancelAtt} late-cancelled</div></div>
      </div>

      <div class="grid-2">
        <div class="card"><div class="card-header"><h3>7-Day Revenue Trend</h3></div><div class="card-body">${FG_CHARTS.barTrend(dash.daily_revenue_trend, 'date', 'revenue')}</div></div>
        <div class="card"><div class="card-header"><h3>Payment Methods</h3></div><div class="card-body">${FG_CHARTS.donut(dash.payment_methods)}</div></div>
      </div>

      <div class="grid-even-2">
        <div class="card"><div class="card-header"><h3>Revenue by Course</h3></div><div class="card-body">${FG_CHARTS.horizontalBars(dash.revenue_by_course, 'course', 'revenue', v => '₹' + Math.round(v).toLocaleString('en-IN'))}</div></div>
        <div class="card"><div class="card-header"><h3>Instructor Leaderboard (Lessons Taught)</h3></div><div class="card-body">${FG_CHARTS.horizontalBars(dash.instructor_performance.slice(0, 6), 'name', 'completed_lessons', v => `${v} lessons`, '#1f4478')}</div></div>
      </div>

      <div class="grid-even-2">
        <div class="card">
          <div class="card-header"><h3>Today's Schedule (${todays.length})</h3><button class="btn btn-outline btn-sm" onclick="navigate('scheduling')">Open Calendar</button></div>
          <div class="table-wrap"><table><thead><tr><th>Time</th><th>Learner</th><th>Instructor</th><th>Vehicle</th><th>Status</th></tr></thead><tbody>
            ${todays.slice(0, 10).map(l => `<tr><td><strong>${l.start_time}</strong></td><td>${esc(l.learner_name)}</td><td>${esc(l.instructor_name)}</td><td><span class="badge badge-navy">${esc(l.vehicle_code)}</span></td><td><span class="badge ${l.status === 'completed' ? 'badge-green' : 'badge-amber'}">${esc(l.status)}</span></td></tr>`).join('') || '<tr><td colspan="5" style="text-align:center;color:#94a3b8;">No lessons today.</td></tr>'}
          </tbody></table></div>
        </div>
        <div class="card">
          <div class="card-header"><h3>Frequent Breakdowns &amp; Cost</h3><button class="btn btn-outline btn-sm" onclick="navigate('fleet')">Manage Fleet</button></div>
          <div class="table-wrap"><table><thead><tr><th>Vehicle</th><th>Breakdowns</th><th>Running Cost</th><th>Status</th></tr></thead><tbody>
            ${dash.vehicle_cost_and_breakdowns.slice(0, 6).map(v => `<tr><td><strong>${esc(v.vehicle_code)}</strong><div style="font-size:11px;color:#64748b;">${esc(v.make_model)}</div></td><td><span class="badge ${v.breakdown_count >= 2 ? 'badge-red' : 'badge-slate'}">${v.breakdown_count}</span></td><td><strong>₹${Math.round(v.running_cost).toLocaleString('en-IN')}</strong></td><td><span class="badge ${v.status === 'available' ? 'badge-green' : v.status === 'breakdown' ? 'badge-red' : 'badge-amber'}">${esc(v.status)}</span></td></tr>`).join('')}
          </tbody></table></div>
        </div>
      </div>
    `;
  } else if (role === 'instructor') {
    const lessons = await api('/scheduling/lessons');
    const todayL = lessons.filter(l => l.scheduled_date === todayStr());
    container.innerHTML = `
      <div class="page-head">
        <div><h2>Instructor Shift Dashboard</h2><p>Welcome, ${esc(state.user.full_name)}. Update lesson progress right from your phone after every class.</p></div>
        <button class="btn btn-outline" onclick="openLeaveModal(${state.user.instructor_id})">Report Sick / Leave</button>
      </div>
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Today's Lessons</div><div class="kpi-val">${todayL.length}</div></div>
        <div class="kpi-card"><div class="kpi-label">Upcoming Total</div><div class="kpi-val">${lessons.filter(l => l.status === 'scheduled').length}</div></div>
        <div class="kpi-card"><div class="kpi-label">Completed</div><div class="kpi-val" style="color:#059669;">${lessons.filter(l => l.status === 'completed').length}</div></div>
        <div class="kpi-card"><div class="kpi-label">Needs Grading</div><div class="kpi-val" style="color:#b45309;">${lessons.filter(l => !l.has_progress && l.status !== 'cancelled').length}</div></div>
      </div>
      <div class="card">
        <div class="card-header"><h3>Your Upcoming &amp; Today's Lessons</h3></div>
        <div class="table-wrap"><table><thead><tr><th>Date &amp; Time</th><th>Learner</th><th>Vehicle</th><th>Pick-up</th><th>Status</th><th>Action</th></tr></thead><tbody>
          ${lessons.slice(0, 12).map(l => `<tr>
            <td><strong>${l.scheduled_date}</strong><div>${l.start_time}–${l.end_time}</div></td>
            <td><strong>${esc(l.learner_name)}</strong><div>Lesson #${l.lesson_number}</div></td>
            <td><span class="badge badge-navy">${esc(l.vehicle_code)}</span></td>
            <td>${l.pickup_required ? esc(l.pickup_address || 'Home pickup') : '—'}</td>
            <td><span class="badge ${l.status === 'completed' ? 'badge-green' : 'badge-amber'}">${esc(l.status)}</span></td>
            <td><div class="btn-group">
              <button class="btn btn-outline btn-sm" onclick="openProgressModal(${l.id},'${esc(l.learner_name)}')">${l.has_progress ? 'Edit Progress' : 'Grade Lesson'}</button>
              <button class="btn btn-outline btn-sm" onclick="openLearnerHistory(${l.learner_id})">History</button>
            </div></td>
          </tr>`).join('')}
        </tbody></table></div>
      </div>
    `;
  } else if (role === 'learner') {
    const lid = state.user.learner_id;
    const [enrs, prog, lessons, invs, lic] = await Promise.all([
      api('/enrollments'),
      api(`/progress/learners/${lid}`),
      api('/scheduling/lessons'),
      api('/finance/invoices'),
      api('/licence/records'),
    ]);
    const active = enrs[0];
    const due = invs.reduce((s, i) => s + i.balance_due, 0);
    const licRec = lic[0];

    container.innerHTML = `
      <div class="page-head">
        <div><h2>My Driving Journey</h2><p>${active ? `${esc(active.course_name)} · ${esc(active.enrollment_code)}` : 'Choose a course to get started'}</p></div>
        <div class="btn-group">
          <button class="btn btn-outline btn-sm" onclick="navigate('mock_tests')">Take Mock Test</button>
          <button class="btn btn-emerald btn-sm" onclick="navigate('scheduling')">${FG_ICONS.plus} Book Lesson</button>
        </div>
      </div>
      ${active && !active.signed_at ? `<div class="alert-banner navy"><span><strong>Action Required:</strong> Please sign your digital enrollment form on your phone/device.</span><button class="btn btn-primary btn-sm" onclick="openSignatureModal(${active.id})">Sign Form Now</button></div>` : ''}
      ${active && active.review_requested && !active.review_rating ? `<div class="alert-banner green"><span><strong>Congratulations on passing!</strong> Share a quick review ${active.next_course_offered_name ? `and check out ${esc(active.next_course_offered_name)}` : ''}.</span><button class="btn btn-emerald btn-sm" onclick="openReviewModal(${active.id})">Leave Review</button></div>` : ''}
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Lessons Remaining</div><div class="kpi-val" style="color:#059669;">${active ? active.remaining_lessons : 0}</div><div class="kpi-sub">${active ? `${active.completed_lessons} done of ${active.total_lessons}` : '—'}</div></div>
        <div class="kpi-card"><div class="kpi-label">Driving Readiness</div><div class="kpi-val">${prog.average_readiness}%</div><div class="kpi-sub">Based on instructor evaluations</div></div>
        <div class="kpi-card"><div class="kpi-label">Simulator Sessions</div><div class="kpi-val">${active ? `${active.simulator_sessions_completed}/${active.simulator_sessions_included}` : '—'}</div><div class="kpi-sub">Included in Car courses</div></div>
        <div class="kpi-card"><div class="kpi-label">Fee Balance Due</div><div class="kpi-val" style="color:${due > 0 ? '#b45309' : '#059669'};">₹${Math.round(due).toLocaleString('en-IN')}</div><div class="kpi-sub">${licRec ? `RTO: ${esc(licRec.stage.replaceAll('_', ' '))}` : 'No licence record'}</div></div>
      </div>
      <div class="grid-even-2">
        <div class="card"><div class="card-header"><h3>Skill Assessment (Latest Average)</h3></div><div class="card-body">${FG_CHARTS.skillBars(prog.average_skills)}</div></div>
        <div class="card"><div class="card-header"><h3>Upcoming Lessons</h3><button class="btn btn-outline btn-sm" onclick="navigate('scheduling')">Manage</button></div>
          <div class="table-wrap"><table><thead><tr><th>Date</th><th>Time</th><th>Instructor</th><th>Vehicle</th></tr></thead><tbody>
            ${lessons.filter(l => l.status === 'scheduled').slice(0, 5).map(l => `<tr><td>${l.scheduled_date}</td><td><strong>${l.start_time}</strong></td><td>${esc(l.instructor_name)}</td><td><span class="badge badge-navy">${esc(l.vehicle_code)}</span></td></tr>`).join('') || '<tr><td colspan="4" class="empty-state">No upcoming lessons booked yet.</td></tr>'}
          </tbody></table></div>
        </div>
      </div>
    `;
  } else {
    // Parent dashboard (read-only, consent-gated)
    if (!state.user.parent_consent_granted) {
      container.innerHTML = `<div class="alert-banner amber"><strong>Consent Required:</strong> Your linked learner has not yet granted permission for parent access. Ask them or FirstGear staff to enable consent.</div>`;
      return;
    }
    const lid = state.user.linked_learner_id;
    const [prog, invs, tests] = await Promise.all([
      api(`/progress/learners/${lid}`),
      api('/finance/invoices'),
      api('/mock-tests/results'),
    ]);
    const due = invs.reduce((s, i) => s + i.balance_due, 0);
    container.innerHTML = `
      <div class="page-head">
        <div><h2>Parent Read-Only View</h2><p>Monitoring progress &amp; payments for <strong>${esc(prog.learner_name)}</strong> (learner consent active).</p></div>
        <span class="badge badge-green">Read-Only Verified</span>
      </div>
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Lessons Completed</div><div class="kpi-val">${prog.completed_lessons}/${prog.total_lessons}</div><div class="kpi-sub">${prog.completion_percentage}% complete</div></div>
        <div class="kpi-card"><div class="kpi-label">Overall Readiness</div><div class="kpi-val" style="color:#059669;">${prog.average_readiness}%</div><div class="kpi-sub">Across ${prog.entries.length} evaluated lessons</div></div>
        <div class="kpi-card"><div class="kpi-label">Mock Tests Taken</div><div class="kpi-val">${tests.length}</div><div class="kpi-sub">${tests[0] ? `Latest: ${tests[0].score_percentage}%` : 'None yet'}</div></div>
        <div class="kpi-card"><div class="kpi-label">Fee Balance Due</div><div class="kpi-val" style="color:${due > 0 ? '#b45309' : '#059669'};">₹${Math.round(due).toLocaleString('en-IN')}</div><div class="kpi-sub">Total paid: ₹${Math.round(invs.reduce((s, i) => s + i.paid_amount, 0)).toLocaleString('en-IN')}</div></div>
      </div>
      <div class="grid-even-2">
        <div class="card"><div class="card-header"><h3>Skills Progress</h3></div><div class="card-body">${FG_CHARTS.skillBars(prog.average_skills)}</div></div>
        <div class="card"><div class="card-header"><h3>Recent Instructor Notes</h3></div><div class="card-body">
          ${prog.entries.slice(0, 4).map(e => `<div style="padding:10px 12px;border:1px solid #e2e8f0;border-radius:8px;margin-bottom:9px;"><strong>Lesson #${e.lesson_number} · ${e.recorded_date}</strong> <span class="badge badge-green">${e.overall_readiness}%</span><div style="font-size:12px;color:#64748b;margin-top:3px;">By ${esc(e.instructor_name)} · ${esc(e.comments || '')}</div></div>`).join('') || '<div class="empty-state">No instructor notes yet.</div>'}
        </div></div>
      </div>
    `;
  }
}

async function triggerReminders() {
  const res = await api('/scheduling/reminders/run', { method: 'POST' });
  toast(`Sent ${res.reminders_sent} reminder notification(s) for lessons in the next ${res.lead_hours}h.`);
}

async function downloadCSVReport() {
  const res = await fetch(`${API_BASE}/analytics/export/csv`, { headers: { Authorization: `Bearer ${state.token}` } });
  const blob = await res.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `firstgear_report_${todayStr()}.csv`;
  a.click();
  toast('CSV report downloaded!');
}

// ---------------- Module A: Enquiries & Learners ----------------
async function renderEnquiries(container, filterStatus = '') {
  const data = await api(`/enquiries?page_size=50${filterStatus ? '&status=' + filterStatus : ''}`);
  container.innerHTML = `
    <div class="page-head">
      <div><h2>Enquiries &amp; Trial Lessons</h2><p>Capture calls, walk-ins &amp; WhatsApp leads. Convert directly to enrolled learners with zero re-entry.</p></div>
      <button class="btn btn-emerald" onclick="openNewEnquiryModal()">${FG_ICONS.plus} New Enquiry</button>
    </div>
    <div class="toolbar">
      <select class="filter-select" onchange="renderEnquiries(document.getElementById('page-content'), this.value)">
        <option value="">All Statuses</option>
        ${['new', 'contacted', 'trial_scheduled', 'converted', 'lost'].map(s => `<option value="${s}" ${filterStatus === s ? 'selected' : ''}>${s.replace('_', ' ')}</option>`).join('')}
      </select>
    </div>
    <div class="card"><div class="table-wrap"><table>
      <thead><tr><th>Lead</th><th>Source</th><th>Preference</th><th>Trial Lesson</th><th>Status</th><th>Action</th></tr></thead>
      <tbody>${data.items.map(e => `
        <tr>
          <td><strong>${esc(e.full_name)}</strong><div style="font-size:11.5px;color:#64748b;">${esc(e.phone)} ${e.email ? '· ' + esc(e.email) : ''}</div></td>
          <td><span class="badge badge-navy">${esc(e.source.replace('_', ' '))}</span></td>
          <td>${esc(e.interested_course_name || e.vehicle_preference)} ${e.prefer_woman_instructor ? '<span class="badge badge-green">Woman inst.</span>' : ''}</td>
          <td>${e.wants_trial ? `<span class="badge badge-amber">Trial ${e.trial_lesson_date || ''}</span>` : '—'}</td>
          <td>
            <select class="filter-select" style="font-size:11.5px;padding:3px 6px;" onchange="updateEnquiryStatus(${e.id}, this.value)" ${e.status === 'converted' ? 'disabled' : ''}>
              ${['new', 'contacted', 'trial_scheduled', 'converted', 'lost'].map(s => `<option value="${s}" ${e.status === s ? 'selected' : ''}>${s.replace('_', ' ')}</option>`).join('')}
            </select>
          </td>
          <td>
            ${e.status !== 'converted'
      ? `<button class="btn btn-emerald btn-sm" onclick='openConvertModal(${JSON.stringify(e).replace(/'/g, "&#39;")})'>Convert &amp; Enroll</button>`
      : `<button class="btn btn-outline btn-sm" onclick="openLearnerHistory(${e.converted_learner_id})">View Learner</button>`}
          </td>
        </tr>`).join('')}</tbody>
    </table></div></div>
  `;
}

async function updateEnquiryStatus(id, status) {
  await api(`/enquiries/${id}`, { method: 'PATCH', body: { status } });
  toast(`Enquiry marked ${status.replace('_', ' ')}.`);
}

function openNewEnquiryModal() {
  openModal('New Enquiry (Call / Walk-in / WhatsApp)', `
    <form id="enq-form"><div class="form-grid">
      <div class="form-group"><label>Full Name</label><input class="form-control" name="full_name" required/></div>
      <div class="form-group"><label>Phone</label><input class="form-control" name="phone" required/></div>
      <div class="form-group"><label>Email (for learner login)</label><input class="form-control" type="email" name="email"/></div>
      <div class="form-group"><label>Age</label><input class="form-control" type="number" name="age" min="16" max="90" value="22"/></div>
      <div class="form-group"><label>Source</label><select class="form-control" name="source"><option value="call">Phone Call</option><option value="walk_in">Walk-in</option><option value="whatsapp">WhatsApp</option><option value="website">Website</option></select></div>
      <div class="form-group"><label>Course Interested In</label><select class="form-control" name="interested_course_id">${state.courses.map(c => `<option value="${c.id}">${c.name} (₹${c.fee})</option>`).join('')}</select></div>
      <div class="form-group"><label>Pick-up Address (if car)</label><input class="form-control" name="pickup_address"/></div>
      <div class="form-group"><label>Preferred Time Slot</label><input class="form-control" name="preferred_time_slot" value="07:00 AM"/></div>
      <div class="form-group"><label class="checkbox-row"><input type="checkbox" name="has_existing_ll"/> Already has Learner's Licence</label></div>
      <div class="form-group"><label class="checkbox-row"><input type="checkbox" name="prefer_woman_instructor"/> Requests Woman Instructor</label></div>
      <div class="form-group"><label class="checkbox-row"><input type="checkbox" name="wants_trial"/> Wants Trial Lesson First</label></div>
      <div class="form-group"><label>Trial Date</label><input class="form-control" type="date" name="trial_lesson_date"/></div>
      <div class="form-group full"><label>Notes</label><textarea class="form-control" name="notes" rows="2"></textarea></div>
    </div></form>
  `, async () => {
    const f = document.getElementById('enq-form');
    const d = formToObj('enq-form');
    d.age = d.age ? Number(d.age) : null;
    d.interested_course_id = Number(d.interested_course_id);
    d.has_existing_ll = f.querySelector('[name="has_existing_ll"]').checked;
    d.prefer_woman_instructor = f.querySelector('[name="prefer_woman_instructor"]').checked;
    d.wants_trial = f.querySelector('[name="wants_trial"]').checked;
    if (!d.trial_lesson_date) delete d.trial_lesson_date;
    await api('/enquiries', { method: 'POST', body: d });
    toast('Enquiry recorded!'); closeModal(); renderEnquiries(document.getElementById('page-content'));
  }, 'Save Enquiry');
}

function openConvertModal(enq) {
  openModal(`Convert to Enrolled Learner — ${enq.full_name}`, `
    <div class="alert-banner green">Zero re-entry: all details from this enquiry transfer automatically to the learner profile, enrollment, invoice &amp; licence tracker.</div>
    <form id="conv-form"><div class="form-grid">
      <div class="form-group full"><label>Course</label><select class="form-control" name="course_id">${state.courses.map(c => `<option value="${c.id}" ${c.id === enq.interested_course_id ? 'selected' : ''}>${c.name} — ₹${c.fee} (${c.total_lessons} × ${c.lesson_duration_minutes}m)</option>`).join('')}</select></div>
      <div class="form-group"><label>Initial Payment Now (₹)</label><input class="form-control" type="number" name="initial_payment" value="4000"/></div>
      <div class="form-group"><label>Payment Method</label><select class="form-control" name="payment_method"><option value="upi">UPI</option><option value="card">Card</option><option value="cash">Cash</option></select></div>
      <div class="form-group"><label>Pass-through Govt RTO Fee (₹)</label><input class="form-control" type="number" name="govt_fee_amount" value="0"/></div>
      <div class="form-group"><label>Ref / UTR No.</label><input class="form-control" name="reference_no"/></div>
    </div></form>
  `, async () => {
    const d = formToObj('conv-form');
    d.course_id = Number(d.course_id);
    d.initial_payment = Number(d.initial_payment || 0);
    d.govt_fee_amount = Number(d.govt_fee_amount || 0);
    const res = await api(`/enquiries/${enq.id}/convert`, { method: 'POST', body: d });
    toast(`${res.message} Invoice: ${res.invoice_number}`);
    closeModal(); renderEnquiries(document.getElementById('page-content'));
  }, 'Convert & Enroll');
}

async function renderLearners(container, search = '') {
  const data = await api(`/learners?page_size=50${search ? '&search=' + encodeURIComponent(search) : ''}`);
  const isStaff = ['admin', 'staff'].includes(state.user.role);
  container.innerHTML = `
    <div class="page-head">
      <div><h2>Learners &amp; Documents (${data.total})</h2><p>Search any learner quickly to view full lesson history, documents, progress &amp; invoices.</p></div>
      ${isStaff ? `<button class="btn btn-emerald" onclick="openNewLearnerModal()">${FG_ICONS.plus} Register Learner</button>` : ''}
    </div>
    <div class="toolbar">
      <input class="search-input" id="lrn-search" placeholder="Search by name, phone, code or email..." value="${esc(search)}" />
      <button class="btn btn-outline btn-sm" onclick="renderLearners(document.getElementById('page-content'), document.getElementById('lrn-search').value)">Search</button>
    </div>
    <div class="card"><div class="table-wrap"><table>
      <thead><tr><th>Learner</th><th>Course &amp; Balance</th><th>LL Status</th><th>Docs</th><th>Preferences</th><th>Action</th></tr></thead>
      <tbody>${data.items.map(l => `
        <tr>
          <td><strong>${esc(l.full_name)}</strong><div style="font-size:11.5px;color:#64748b;">${esc(l.learner_code)} · ${esc(l.phone)}</div></td>
          <td>${l.active_course ? `<strong>${esc(l.active_course)}</strong><div style="font-size:11.5px;color:#059669;">${l.remaining_lessons} left (${l.completed_lessons}/${l.total_lessons})</div>` : '<span style="color:#94a3b8;">Not enrolled</span>'}</td>
          <td><span class="badge ${l.has_permanent_dl ? 'badge-green' : l.has_existing_ll ? 'badge-navy' : 'badge-amber'}">${l.has_permanent_dl ? 'DL Held' : l.has_existing_ll ? 'LL Held' : 'No LL Yet'}</span></td>
          <td><span class="badge ${l.doc_count > 0 ? 'badge-green' : 'badge-slate'}">${l.doc_count} file(s)</span></td>
          <td>${esc(l.vehicle_preference)} ${l.prefer_woman_instructor ? '<span class="badge badge-green">Woman inst.</span>' : ''}</td>
          <td><button class="btn btn-outline btn-sm" onclick="openLearnerHistory(${l.id})">Full History</button></td>
        </tr>`).join('')}</tbody>
    </table></div></div>
  `;
}

function openNewLearnerModal() {
  openModal('Register New Learner', `
    <form id="new-lrn-form"><div class="form-grid">
      <div class="form-group"><label>Full Name</label><input class="form-control" name="full_name" required/></div>
      <div class="form-group"><label>Phone</label><input class="form-control" name="phone" required/></div>
      <div class="form-group"><label>Email (portal login)</label><input class="form-control" type="email" name="email"/></div>
      <div class="form-group"><label>Age</label><input class="form-control" type="number" name="age" min="16" max="90" value="21"/></div>
      <div class="form-group"><label>Vehicle Preference</label><select class="form-control" name="vehicle_preference"><option value="car">Car</option><option value="scooter">Scooter</option></select></div>
      <div class="form-group"><label>Pick-up Address</label><input class="form-control" name="pickup_address"/></div>
      <div class="form-group"><label class="checkbox-row"><input type="checkbox" name="has_existing_ll"/> Has Learner's Licence</label></div>
      <div class="form-group"><label class="checkbox-row"><input type="checkbox" name="prefer_woman_instructor"/> Prefers Woman Instructor</label></div>
    </div></form>
  `, async () => {
    const f = document.getElementById('new-lrn-form');
    const d = formToObj('new-lrn-form');
    d.age = Number(d.age || 21);
    d.has_existing_ll = f.querySelector('[name="has_existing_ll"]').checked;
    d.prefer_woman_instructor = f.querySelector('[name="prefer_woman_instructor"]').checked;
    await api('/learners', { method: 'POST', body: d });
    toast('Learner registered!'); closeModal(); renderLearners(document.getElementById('page-content'));
  });
}

async function openLearnerHistory(learnerId) {
  const h = await api(`/learners/${learnerId}`);
  const l = h.learner;
  const isStaff = ['admin', 'staff'].includes(state.user.role);
  openModal(`Learner Profile — ${l.full_name} (${l.learner_code})`, `
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;padding-bottom:14px;border-bottom:1px solid #e2e8f0;margin-bottom:14px;">
      <div style="font-size:13px;"><strong>${esc(l.phone)}</strong> · ${esc(l.email || '—')}<div style="color:#64748b;">${esc(l.address || '')} ${l.pickup_address ? `(Pick-up: ${esc(l.pickup_address)})` : ''}</div></div>
      <div>${h.licence ? `<span class="badge badge-navy">RTO: ${esc(h.licence.stage.replaceAll('_', ' '))}</span>` : ''}</div>
    </div>
    <h4 style="color:#0f2544;margin-bottom:8px;">Enrollments</h4>
    ${h.enrollments.map(e => `<div style="padding:10px 12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;">
      <div><strong>${esc(e.course_name)}</strong> (${esc(e.enrollment_code)})<div style="font-size:12px;color:#64748b;">Completed: ${e.completed_lessons}/${e.total_lessons} · Remaining: ${e.remaining_lessons} · Signed: ${e.signed_at ? 'Yes' : 'Pending'}</div></div>
      <div class="btn-group">
        ${!e.signed_at && (isStaff || state.user.role === 'learner') ? `<button class="btn btn-outline btn-sm" onclick="closeModal();openSignatureModal(${e.id})">Sign Form</button>` : ''}
        ${isStaff ? `<button class="btn btn-emerald btn-sm" onclick="addExtraLesson(${e.id})">+1 Extra (₹450)</button>` : ''}
      </div>
    </div>`).join('') || '<p style="color:#94a3b8;">No enrollments.</p>'}
    ${isStaff ? `
      <h4 style="color:#0f2544;margin:14px 0 8px;">Private Documents (${h.documents.length})</h4>
      <div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px;">
        ${h.documents.map(d => `<span class="badge ${d.verification_status === 'verified' ? 'badge-green' : 'badge-amber'}">${esc(d.doc_type)}: ${esc(d.original_filename)}</span>`).join('') || '<span style="color:#94a3b8;font-size:12.5px;">No documents uploaded yet.</span>'}
      </div>
      <form id="doc-up-form" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
        <select class="form-control" name="doc_type" style="width:150px;"><option value="id_proof">ID Proof</option><option value="address_proof">Address Proof</option><option value="photo">Photograph</option><option value="ll_copy">LL Copy</option></select>
        <input class="form-control" type="file" name="file" accept=".pdf,.png,.jpg,.jpeg,.webp" style="flex:1;" required/>
        <button class="btn btn-primary btn-sm" type="submit">Upload</button>
      </form>
    ` : ''}
    <h4 style="color:#0f2544;margin:14px 0 8px;">Recent Progress Notes (${h.progress.length})</h4>
    ${h.progress.slice(0, 3).map(p => `<div style="padding:8px 10px;border:1px solid #e2e8f0;border-radius:7px;margin-bottom:6px;font-size:12.5px;"><strong>Lesson #${p.lesson_number}</strong> (${p.recorded_date}) — Readiness <strong>${p.overall_readiness}%</strong> · Hill: ${p.hill_start_score}/5 · Reverse: ${p.reversing_score}/5<div style="color:#64748b;">${esc(p.comments || '')}</div></div>`).join('') || '<p style="color:#94a3b8;font-size:12.5px;">No progress logs yet.</p>'}
  `, null, 'Close', true);

  const up = document.getElementById('doc-up-form');
  if (up) up.onsubmit = async (ev) => {
    ev.preventDefault();
    const fd = new FormData(up);
    await api(`/learners/${learnerId}/documents`, { method: 'POST', body: fd });
    toast('Document uploaded securely!');
    openLearnerHistory(learnerId);
  };
}

async function addExtraLesson(enrollmentId) {
  const res = await api(`/enrollments/${enrollmentId}/extra-lessons`, { method: 'POST', body: { quantity: 1, mark_paid: false } });
  toast(`Added 1 extra lesson! Invoice ${res.invoice_number} (₹${res.invoice_total}) created.`);
  closeModal();
}

// ---------------- Digital Signature Pad & Review ----------------
function openSignatureModal(enrollmentId) {
  openModal('Sign Digital Enrollment Form', `
    <p style="font-size:13px;color:#475569;margin-bottom:10px;">Draw your signature below using mouse or finger (mobile-ready).</p>
    <canvas id="sig-canvas" class="sig-canvas" width="560" height="150"></canvas>
    <div style="margin-top:8px;"><button class="btn btn-outline btn-sm" id="sig-clear">Clear Signature</button></div>
  `, async () => {
    const canvas = document.getElementById('sig-canvas');
    const dataUrl = canvas.toDataURL('image/png');
    await api(`/enrollments/${enrollmentId}/sign`, { method: 'POST', body: { signature_data: dataUrl } });
    toast('Enrollment form signed digitally!');
    closeModal();
    navigate(state.route);
  }, 'Save Signature');

  const canvas = document.getElementById('sig-canvas');
  const ctx = canvas.getContext('2d');
  ctx.lineWidth = 2.5;
  ctx.lineCap = 'round';
  ctx.strokeStyle = '#0f2544';
  let drawing = false;
  const pos = (e) => {
    const r = canvas.getBoundingClientRect();
    const p = e.touches ? e.touches[0] : e;
    return { x: (p.clientX - r.left) * (canvas.width / r.width), y: (p.clientY - r.top) * (canvas.height / r.height) };
  };
  canvas.addEventListener('pointerdown', (e) => { drawing = true; const p = pos(e); ctx.beginPath(); ctx.moveTo(p.x, p.y); });
  canvas.addEventListener('pointermove', (e) => { if (!drawing) return; const p = pos(e); ctx.lineTo(p.x, p.y); ctx.stroke(); });
  window.addEventListener('pointerup', () => { drawing = false; });
  document.getElementById('sig-clear').onclick = () => ctx.clearRect(0, 0, canvas.width, canvas.height);
}

function openReviewModal(enrollmentId) {
  let rating = 5;
  openModal('Rate FirstGear Driving School', `
    <div class="form-group"><label>Your Rating</label><div class="star-row">${[1, 2, 3, 4, 5].map(n => `<button type="button" class="star-btn ${n <= 5 ? 'on' : ''}" data-n="${n}">${n} ★</button>`).join('')}</div></div>
    <div class="form-group"><label>Your Review</label><textarea class="form-control" id="rev-txt" rows="3" placeholder="Tell future Pune learners about your experience!"></textarea></div>
  `, async () => {
    await api(`/enrollments/${enrollmentId}/review`, { method: 'POST', body: { rating, comment: document.getElementById('rev-txt').value } });
    toast('Thank you for your review!');
    closeModal(); navigate('dashboard');
  }, 'Submit Review');
  document.querySelectorAll('.star-btn').forEach(b => b.onclick = () => {
    rating = Number(b.dataset.n);
    document.querySelectorAll('.star-btn').forEach(x => x.classList.toggle('on', Number(x.dataset.n) <= rating));
  });
}

// ---------------- Courses ----------------
async function renderCourses(container) {
  const courses = await api('/courses');
  container.innerHTML = `
    <div class="page-head"><div><h2>Courses &amp; Packages</h2><p>Transparent FirstGear course pricing. GST &amp; government RTO fees shown separately on invoices.</p></div></div>
    <div class="grid-4">
      ${courses.map(c => `
        <div class="card" style="margin-bottom:0;border-top:4px solid ${c.code === 'CAR_LICENCE' ? '#059669' : '#0f2544'};">
          <div class="card-body">
            <span class="badge ${c.vehicle_type === 'car' ? 'badge-navy' : 'badge-green'}">${esc(c.vehicle_type)}</span>
            <h3 style="font-size:18px;color:#0f2544;margin:10px 0 4px;">${esc(c.name)}</h3>
            <div style="font-size:26px;font-weight:800;color:#059669;margin-bottom:10px;">₹${Math.round(c.fee).toLocaleString('en-IN')}${c.is_per_lesson ? '<span style="font-size:12px;color:#64748b;font-weight:500;"> / lesson</span>' : ''}</div>
            <p style="font-size:12.5px;color:#64748b;margin-bottom:14px;">${esc(c.description || '')}</p>
            <div style="font-size:12.5px;display:flex;flex-direction:column;gap:5px;color:#334155;">
              <div>✓ <strong>${c.total_lessons}</strong> lessons × <strong>${c.lesson_duration_minutes} min</strong></div>
              ${c.includes_pickup ? '<div>✓ Home pick-up included</div>' : ''}
              ${c.road_signs_class_included ? '<div>✓ Road signs &amp; theory class</div>' : ''}
              ${c.simulator_sessions_included ? `<div>✓ <strong>${c.simulator_sessions_included}</strong> simulator sessions</div>` : ''}
              ${c.includes_licence_assistance ? '<div>✓ Licence forms, RTO booking &amp; test car</div>' : ''}
            </div>
            ${state.user.role === 'admin' ? `<button class="btn btn-outline btn-sm" style="margin-top:14px;width:100%;" onclick='openEditCourseModal(${JSON.stringify(c).replace(/'/g, "&#39;")})'>Edit Course Pricing</button>` : ''}
          </div>
        </div>`).join('')}
    </div>
  `;
}

function openEditCourseModal(c) {
  openModal(`Edit Course — ${c.name}`, `
    <form id="edit-crs-form"><div class="form-grid">
      <div class="form-group"><label>Course Name</label><input class="form-control" name="name" value="${esc(c.name)}" required/></div>
      <div class="form-group"><label>Fee (₹)</label><input class="form-control" type="number" name="fee" value="${c.fee}" required/></div>
      <div class="form-group"><label>Total Lessons</label><input class="form-control" type="number" name="total_lessons" value="${c.total_lessons}" required/></div>
      <div class="form-group"><label>Duration (min)</label><input class="form-control" type="number" name="lesson_duration_minutes" value="${c.lesson_duration_minutes}" required/></div>
      <div class="form-group full"><label>Description</label><textarea class="form-control" name="description" rows="2">${esc(c.description || '')}</textarea></div>
    </div></form>
  `, async () => {
    const d = formToObj('edit-crs-form');
    d.fee = Number(d.fee); d.total_lessons = Number(d.total_lessons); d.lesson_duration_minutes = Number(d.lesson_duration_minutes);
    await api(`/courses/${c.id}`, { method: 'PUT', body: d });
    toast('Course updated!'); closeModal();
    state.courses = await api('/courses');
    renderCourses(document.getElementById('page-content'));
  }, 'Save Changes');
}

// ---------------- Module B: Smart Lesson Scheduling ----------------
async function renderScheduling(container, dateFilter = '') {
  const [lessons, enrollments] = await Promise.all([
    api(`/scheduling/lessons${dateFilter ? '?scheduled_date=' + dateFilter : ''}`),
    ['admin', 'staff', 'learner'].includes(state.user.role) ? api('/enrollments') : Promise.resolve([]),
  ]);
  const canBook = ['admin', 'staff', 'learner'].includes(state.user.role);
  container.innerHTML = `
    <div class="page-head">
      <div><h2>Smart Lesson Scheduling</h2><p>6 AM – 8 PM · Anti-double-booking engine · Car 45m, Scooter 30m, Refresher 60m · &lt;3h cancel deducts 1 lesson.</p></div>
      <div class="btn-group">
        ${['admin', 'staff'].includes(state.user.role) ? `<button class="btn btn-outline btn-sm" onclick="triggerReminders()">${FG_ICONS.bell} Send 24h Reminders</button>` : ''}
        ${canBook ? `<button class="btn btn-emerald" onclick='openBookLessonModal(${JSON.stringify(enrollments).replace(/'/g, "&#39;")})'>${FG_ICONS.plus} Book Lesson</button>` : ''}
      </div>
    </div>
    <div class="toolbar">
      <input class="filter-select" type="date" id="sch-date" value="${dateFilter}" />
      <button class="btn btn-outline btn-sm" onclick="renderScheduling(document.getElementById('page-content'), document.getElementById('sch-date').value)">Filter Date</button>
      <button class="btn btn-outline btn-sm" onclick="renderScheduling(document.getElementById('page-content'), '${todayStr()}')">Today</button>
      <button class="btn btn-outline btn-sm" onclick="renderScheduling(document.getElementById('page-content'), '')">Show All</button>
    </div>
    <div class="card"><div class="table-wrap"><table>
      <thead><tr><th>Date &amp; Slot</th><th>Learner / #</th><th>Instructor</th><th>Vehicle</th><th>Pick-up / Flags</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody>${lessons.length ? lessons.map(l => `
        <tr>
          <td><strong>${l.scheduled_date}</strong><div style="font-size:12px;color:#059669;font-weight:600;">${l.start_time} – ${l.end_time} (${l.duration_minutes}m)</div></td>
          <td><strong>${esc(l.learner_name)}</strong><div style="font-size:11.5px;color:#64748b;">Lesson #${l.lesson_number} · ${esc(l.course_name)}</div></td>
          <td>${esc(l.instructor_name)} ${l.instructor_gender === 'female' ? '<span class="badge badge-green">F</span>' : ''}</td>
          <td><span class="badge badge-navy">${esc(l.vehicle_code)}</span></td>
          <td>${l.pickup_required ? `<span class="badge badge-navy">Pick-up</span>` : ''} ${l.prefer_woman_instructor ? `<span class="badge badge-green">Woman Req.</span>` : ''} ${l.is_extra ? `<span class="badge badge-amber">Extra</span>` : ''}</td>
          <td><span class="badge ${l.status === 'completed' ? 'badge-green' : l.status === 'scheduled' ? 'badge-navy' : 'badge-red'}">${esc(l.status.replace('_', ' '))}</span></td>
          <td><div class="btn-group">
            ${l.status === 'scheduled' && ['admin', 'staff', 'instructor'].includes(state.user.role) ? `<button class="btn btn-emerald btn-sm" onclick="openProgressModal(${l.id},'${esc(l.learner_name)}')">Complete &amp; Grade</button>` : ''}
            ${l.status === 'scheduled' && canBook ? `<button class="btn btn-outline btn-sm" onclick="openRescheduleModal(${l.id},'${l.scheduled_date}','${l.start_time}','${esc(l.learner_name)}')">Reschedule</button>` : ''}
            ${l.status === 'scheduled' && canBook ? `<button class="btn btn-danger btn-sm" onclick="confirmCancelLesson(${l.id},'${l.scheduled_date} ${l.start_time}')">Cancel</button>` : ''}
          </div></td>
        </tr>`).join('') : '<tr><td colspan="7"><div class="empty-state">No lessons found for this filter.</div></td></tr>'}</tbody>
    </table></div></div>
  `;
}

function openBookLessonModal(enrollments) {
  if (!enrollments.length) { toast('No active enrollments available to book.', 'warn'); return; }
  openModal('Book Lesson (Live Availability Check)', `
    <div class="alert-banner navy"><span><strong>Step 1:</strong> Pick enrollment, date &amp; time, then click <strong>Check Free Instructors &amp; Vehicles</strong> to load conflict-free slots.</span></div>
    <form id="book-form">
      <div class="form-grid">
        <div class="form-group full"><label>Enrollment</label><select class="form-control" name="enrollment_id" id="bk-enr">${enrollments.map(e => `<option value="${e.id}" data-vt="${e.vehicle_type}" data-dur="${e.lesson_duration_minutes}">${esc(e.learner_name)} — ${esc(e.course_name)} (${e.remaining_lessons} left)</option>`).join('')}</select></div>
        <div class="form-group"><label>Date</label><input class="form-control" type="date" name="scheduled_date" id="bk-date" value="${todayStr()}" required/></div>
        <div class="form-group"><label>Start Time (06:00 – 19:15)</label><input class="form-control" type="time" name="start_time" id="bk-time" value="08:00" required/></div>
        <div class="form-group"><label class="checkbox-row"><input type="checkbox" id="bk-woman"/> Request a woman instructor</label></div>
        <div class="form-group"><label class="checkbox-row"><input type="checkbox" id="bk-pickup"/> Home pick-up needed</label></div>
        <div class="form-group full"><button type="button" class="btn btn-primary" style="width:100%;" id="bk-check">Check Free Instructors &amp; Vehicles</button></div>
        <div class="form-group"><label>Available Instructor</label><select class="form-control" name="instructor_id" id="bk-inst" required><option value="">Check availability first</option></select></div>
        <div class="form-group"><label>Available Vehicle</label><select class="form-control" name="vehicle_id" id="bk-veh" required><option value="">Check availability first</option></select></div>
        <div class="form-group full"><label class="checkbox-row"><input type="checkbox" id="bk-extra"/> Book as Extra Lesson (charges configured extra lesson fee)</label></div>
      </div>
    </form>
  `, async () => {
    const enrId = Number(document.getElementById('bk-enr').value);
    const instId = Number(document.getElementById('bk-inst').value);
    const vehId = Number(document.getElementById('bk-veh').value);
    if (!instId || !vehId) { toast('Please check availability and choose an instructor & vehicle.', 'warn'); throw new Error('missing'); }
    const res = await api('/scheduling/lessons', {
      method: 'POST',
      body: {
        enrollment_id: enrId,
        instructor_id: instId,
        vehicle_id: vehId,
        scheduled_date: document.getElementById('bk-date').value,
        start_time: document.getElementById('bk-time').value,
        prefer_woman_instructor: document.getElementById('bk-woman').checked,
        pickup_required: document.getElementById('bk-pickup').checked,
        is_extra: document.getElementById('bk-extra').checked,
      },
    });
    toast(`Lesson #${res.lesson_number} booked for ${res.scheduled_date} (${res.start_time}–${res.end_time})!`);
    closeModal(); renderScheduling(document.getElementById('page-content'));
  }, 'Confirm Booking');

  document.getElementById('bk-check').onclick = async () => {
    const opt = document.getElementById('bk-enr').selectedOptions[0];
    const vt = opt.dataset.vt || 'car';
    const dur = opt.dataset.dur || '45';
    const dt = document.getElementById('bk-date').value;
    const tm = document.getElementById('bk-time').value;
    const wom = document.getElementById('bk-woman').checked;
    const av = await api(`/scheduling/availability?scheduled_date=${dt}&start_time=${tm}&duration_minutes=${dur}&vehicle_type=${vt}&prefer_woman_instructor=${wom}`);
    document.getElementById('bk-inst').innerHTML = av.instructors.length
      ? av.instructors.map(i => `<option value="${i.id}">${esc(i.name)} (${i.gender}, ${i.shift_type})</option>`).join('')
      : '<option value="">No free matching instructor</option>';
    document.getElementById('bk-veh').innerHTML = av.vehicles.length
      ? av.vehicles.map(v => `<option value="${v.id}">${v.vehicle_code} — ${v.make_model}</option>`).join('')
      : '<option value="">No free matching vehicle</option>';
    toast(`Found ${av.instructors.length} free instructor(s) & ${av.vehicles.length} free ${vt}(s)!`);
  };
}

function openRescheduleModal(lessonId, curDate, curTime, learnerName) {
  openModal(`Reschedule Lesson — ${learnerName}`, `
    <form id="resch-form"><div class="form-grid">
      <div class="form-group"><label>New Date</label><input class="form-control" type="date" name="scheduled_date" value="${curDate}" required/></div>
      <div class="form-group"><label>New Start Time (15-min slot)</label><input class="form-control" type="time" step="900" name="start_time" value="${curTime}" required/></div>
    </div></form>
  `, async () => {
    const d = formToObj('resch-form');
    await api(`/scheduling/lessons/${lessonId}/reschedule`, { method: 'PATCH', body: d });
    toast('Lesson rescheduled & learner notified!'); closeModal();
    renderScheduling(document.getElementById('page-content'));
  }, 'Save New Slot');
}

function confirmCancelLesson(lessonId, label) {
  confirmDialog(
    'Cancel Lesson?',
    `Are you sure you want to cancel the lesson at <strong>${esc(label)}</strong>?<br/><br/><span style="color:#b45309;font-weight:600;">Policy: Cancellations less than 3 hours before start count as 1 used lesson.</span>`,
    async () => {
      const res = await api(`/scheduling/lessons/${lessonId}/cancel`, { method: 'POST', body: { reason: 'User requested cancellation' } });
      toast(res.late_cancel_deducted ? 'Late cancel (<3h): 1 lesson deducted.' : 'Cancelled with no deduction!', res.late_cancel_deducted ? 'warn' : 'ok');
      renderScheduling(document.getElementById('page-content'));
    },
    true
  );
}

// ---------------- Module C: Progress Tracking ----------------
async function renderProgress(container) {
  let targetId = state.user.learner_id || state.user.linked_learner_id;
  let learnersList = [];
  if (['admin', 'staff', 'instructor'].includes(state.user.role)) {
    const lr = await api('/learners?page_size=50');
    learnersList = lr.items;
    if (!targetId && learnersList.length) targetId = learnersList[0].id;
  }
  if (state.user.role === 'parent' && !state.user.parent_consent_granted) {
    container.innerHTML = `<div class="alert-banner amber"><strong>Consent Required:</strong> Your linked learner has not yet granted permission for parent access. Ask them or FirstGear staff to enable consent.</div>`;
    return;
  }
  if (!targetId) { container.innerHTML = '<div class="empty-state">No learner found.</div>'; return; }
  const prog = await api(`/progress/learners/${targetId}`);

  container.innerHTML = `
    <div class="page-head">
      <div><h2>Learner Progress Tracking</h2><p>Shared across instructors for seamless handover · Read-only for parents (with consent).</p></div>
      ${learnersList.length ? `<select class="filter-select" id="prog-lrn-sel">${learnersList.map(l => `<option value="${l.id}" ${l.id === targetId ? 'selected' : ''}>${esc(l.full_name)} (${esc(l.learner_code)})</option>`).join('')}</select>` : ''}
    </div>
    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-label">Completed</div><div class="kpi-val">${prog.completed_lessons}</div></div>
      <div class="kpi-card"><div class="kpi-label">Remaining</div><div class="kpi-val" style="color:#059669;">${prog.remaining_lessons}</div></div>
      <div class="kpi-card"><div class="kpi-label">Course Progress</div><div class="kpi-val">${prog.completion_percentage}%</div></div>
      <div class="kpi-card"><div class="kpi-label">Overall Readiness</div><div class="kpi-val" style="color:${prog.average_readiness >= 70 ? '#059669' : '#b45309'};">${prog.average_readiness}%</div></div>
    </div>
    <div class="grid-even-2">
      <div class="card"><div class="card-header"><h3>Average Skill Ratings (1–5)</h3></div><div class="card-body">${FG_CHARTS.skillBars(prog.average_skills)}</div></div>
      <div class="card"><div class="card-header"><h3>Handover Log (${prog.entries.length} lessons)</h3></div><div class="card-body">
        ${prog.entries.length ? prog.entries.map(e => `
          <div style="padding:11px 13px;border:1px solid #e2e8f0;border-radius:8px;margin-bottom:9px;">
            <div style="display:flex;justify-content:space-between;"><strong>Lesson #${e.lesson_number} · ${e.recorded_date}</strong><span class="badge ${e.overall_readiness >= 75 ? 'badge-green' : 'badge-amber'}">${e.overall_readiness}%</span></div>
            <div style="font-size:11.5px;color:#64748b;margin:3px 0;">Instructor: ${esc(e.instructor_name)} · Skills: ${esc(e.skills_practised || '')}</div>
            <div style="font-size:12px;color:#334155;">${esc(e.comments || '')}</div>
          </div>`).join('') : '<div class="empty-state">No evaluated lessons yet.</div>'}
      </div></div>
    </div>
  `;
  const sel = document.getElementById('prog-lrn-sel');
  if (sel) sel.onchange = async () => {
    const p2 = await api(`/progress/learners/${sel.value}`);
    const tmp = document.createElement('div');
    state._overrideProgLearner = Number(sel.value);
    container.querySelector('.grid-even-2').children[0].querySelector('.card-body').innerHTML = FG_CHARTS.skillBars(p2.average_skills);
    const kvals = container.querySelectorAll('.kpi-val');
    kvals[0].textContent = p2.completed_lessons; kvals[1].textContent = p2.remaining_lessons;
    kvals[2].textContent = p2.completion_percentage + '%'; kvals[3].textContent = p2.average_readiness + '%';
    container.querySelector('.grid-even-2').children[1].querySelector('.card-header h3').textContent = `Handover Log (${p2.entries.length} lessons)`;
    container.querySelector('.grid-even-2').children[1].querySelector('.card-body').innerHTML = p2.entries.length
      ? p2.entries.map(e => `<div style="padding:11px 13px;border:1px solid #e2e8f0;border-radius:8px;margin-bottom:9px;"><div style="display:flex;justify-content:space-between;"><strong>Lesson #${e.lesson_number} · ${e.recorded_date}</strong><span class="badge ${e.overall_readiness >= 75 ? 'badge-green' : 'badge-amber'}">${e.overall_readiness}%</span></div><div style="font-size:11.5px;color:#64748b;margin:3px 0;">Instructor: ${esc(e.instructor_name)}</div><div style="font-size:12px;">${esc(e.comments || '')}</div></div>`).join('')
      : '<div class="empty-state">No evaluated lessons yet.</div>';
  };
}

function openProgressModal(lessonId, learnerName) {
  const skills = [
    ['steering_score', 'Steering Control'],
    ['braking_score', 'Braking & Clutch'],
    ['parking_score', 'Parking'],
    ['reversing_score', 'Reverse Parking'],
    ['hill_start_score', 'Hill Start'],
    ['road_awareness_score', 'Road Awareness'],
  ];
  const vals = { steering_score: 4, braking_score: 4, parking_score: 3, reversing_score: 3, hill_start_score: 2, road_awareness_score: 4 };

  openModal(`Evaluate Lesson — ${learnerName}`, `
    <div style="display:flex;flex-direction:column;gap:12px;">
      ${skills.map(([k, lbl]) => `
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong style="font-size:13px;color:#0f2544;">${lbl}</strong>
          <div class="score-selector" data-key="${k}">
            ${[1, 2, 3, 4, 5].map(n => `<button type="button" class="score-pill ${vals[k] === n ? 'active' : ''}" data-n="${n}">${n}</button>`).join('')}
          </div>
        </div>`).join('')}
      <div class="form-group"><label>Skills Practised</label><input class="form-control" id="pr-skills" value="Steering, Reverse parking, Hill start"/></div>
      <div class="form-group"><label>Instructor Comments (visible to next instructor &amp; parent)</label><textarea class="form-control" id="pr-comments" rows="2" placeholder="Note strengths and what needs practice next..."></textarea></div>
    </div>
  `, async () => {
    const res = await api(`/progress/lessons/${lessonId}`, {
      method: 'POST',
      body: { ...vals, skills_practised: document.getElementById('pr-skills').value, comments: document.getElementById('pr-comments').value },
    });
    toast(`Progress saved! Overall readiness: ${res.overall_readiness}%`);
    closeModal(); navigate(state.route);
  }, 'Complete & Save Progress');

  document.querySelectorAll('.score-selector').forEach(row => {
    const key = row.dataset.key;
    row.querySelectorAll('.score-pill').forEach(btn => {
      btn.onclick = () => {
        vals[key] = Number(btn.dataset.n);
        row.querySelectorAll('.score-pill').forEach(b => b.classList.toggle('active', Number(b.dataset.n) === vals[key]));
      };
    });
  });
}

// ---------------- Instructors & Leave ----------------
async function renderInstructors(container) {
  const [list, leaves] = await Promise.all([
    api('/instructors'),
    api('/instructors/leave'),
  ]);
  const isStaff = ['admin', 'staff'].includes(state.user.role);
  container.innerHTML = `
    <div class="page-head">
      <div><h2>Instructors (${list.length})</h2><p>Morning &amp; evening shifts, women instructors, hourly pay rates, and sick-leave cover reporting.</p></div>
    </div>
    <div class="card"><div class="table-wrap"><table>
      <thead><tr><th>Instructor</th><th>Gender</th><th>Shift</th><th>Specialization</th><th>Hourly Rate</th><th>Lessons (Done / Next)</th><th>Action</th></tr></thead>
      <tbody>${list.map(i => `
        <tr>
          <td><strong>${esc(i.full_name)}</strong><div style="font-size:11px;color:#64748b;">${esc(i.employee_code)} · ${esc(i.phone)}</div></td>
          <td><span class="badge ${i.gender === 'female' ? 'badge-green' : 'badge-slate'}">${esc(i.gender)}</span></td>
          <td><span class="badge badge-navy">${esc(i.shift_type)}</span></td>
          <td>${esc(i.specialization)}</td>
          <td><strong>₹${i.hourly_rate}/hr</strong></td>
          <td>${i.completed_lessons} done · ${i.upcoming_lessons} upcoming</td>
          <td><div class="btn-group">
            ${state.user.role === 'admin' ? `<button class="btn btn-primary btn-sm" onclick='openEditInstructorModal(${JSON.stringify(i).replace(/'/g, "&#39;")})'>Edit</button>` : ''}
            ${(isStaff || state.user.instructor_id === i.id) ? `<button class="btn btn-outline btn-sm" onclick="openLeaveModal(${i.id})">Report Leave</button>` : '<span style="font-size:11.5px;color:#94a3b8;">—</span>'}
          </div></td>
        </tr>`).join('')}</tbody>
    </table></div></div>
    <div class="card" style="margin-top:18px;">
      <div class="card-header"><h3>Reported Leave &amp; Cover Log (${leaves.length})</h3></div>
      <div class="table-wrap"><table>
        <thead><tr><th>Instructor</th><th>Date</th><th>Shift</th><th>Reason</th><th>Status</th></tr></thead>
        <tbody>${leaves.length ? leaves.map(lv => `
          <tr>
            <td><strong>${esc(lv.instructor_name)}</strong></td>
            <td>${lv.leave_date}</td>
            <td><span class="badge badge-navy">${esc(lv.shift.replace('_', ' '))}</span></td>
            <td>${esc(lv.reason || '—')}</td>
            <td><span class="badge ${lv.status === 'covered' ? 'badge-green' : 'badge-amber'}">${esc(lv.status)}</span></td>
          </tr>`).join('') : '<tr><td colspan="5"><div class="empty-state">No leave records reported.</div></td></tr>'}</tbody>
      </table></div>
    </div>
  `;
}

function openLeaveModal(instructorId) {
  openModal('Report Instructor Sick / Leave', `
    <form id="lv-form"><div class="form-grid">
      <div class="form-group"><label>Date</label><input class="form-control" type="date" name="leave_date" value="${todayStr()}" required/></div>
      <div class="form-group"><label>Shift</label><select class="form-control" name="shift"><option value="full_day">Full Day</option><option value="morning">Morning (6 AM–2 PM)</option><option value="evening">Evening (12 PM–8 PM)</option></select></div>
      <div class="form-group full"><label>Reason</label><input class="form-control" name="reason" value="Sick leave"/></div>
    </div></form>
  `, async () => {
    const d = formToObj('lv-form');
    d.instructor_id = instructorId;
    const res = await api('/instructors/leave', { method: 'POST', body: d });
    toast(`Leave recorded! ${res.affected_lessons.length} lesson(s) flagged for cover.`);
    closeModal();
    await renderInstructors(document.getElementById('page-content'));
  }, 'Submit Leave');
}

function openEditInstructorModal(inst) {
  openModal(`Edit Instructor — ${inst.full_name}`, `
    <form id="edit-inst-form"><div class="form-grid">
      <div class="form-group"><label>Shift</label><select class="form-control" name="shift_type"><option value="morning" ${inst.shift_type === 'morning' ? 'selected' : ''}>Morning (6 AM–2 PM)</option><option value="evening" ${inst.shift_type === 'evening' ? 'selected' : ''}>Evening (12 PM–8 PM)</option><option value="both" ${inst.shift_type === 'both' ? 'selected' : ''}>Both Shifts</option></select></div>
      <div class="form-group"><label>Hourly Rate (₹)</label><input class="form-control" type="number" name="hourly_rate" value="${inst.hourly_rate}" required/></div>
      <div class="form-group"><label>Specialization</label><select class="form-control" name="specialization"><option value="car" ${inst.specialization === 'car' ? 'selected' : ''}>Car</option><option value="scooter" ${inst.specialization === 'scooter' ? 'selected' : ''}>Scooter</option><option value="both" ${inst.specialization === 'both' ? 'selected' : ''}>Both</option></select></div>
      <div class="form-group"><label>Phone</label><input class="form-control" name="phone" value="${esc(inst.phone)}"/></div>
    </div></form>
  `, async () => {
    const d = formToObj('edit-inst-form'); d.hourly_rate = Number(d.hourly_rate);
    await api(`/instructors/${inst.id}`, { method: 'PUT', body: d });
    toast('Instructor updated!'); closeModal();
    renderInstructors(document.getElementById('page-content'));
  }, 'Save Changes');
}

// ---------------- Account Settings & Change Password (All 5 Roles) ----------------
async function renderAccountPassword(container) {
  container.innerHTML = `
    <div class="page-head">
      <div><h2>Account &amp; Password Security</h2><p>Update your password safely. Changing your password invalidates all other active sessions.</p></div>
    </div>
    ${state.user.password_policy_update_required ? `<div class="alert-banner amber"><strong>Security Update Recommended:</strong> Your current password does not meet FirstGear's updated strong password policy. Please set a new strong password below.</div>` : ''}
    <div class="card" style="max-width:620px;">
      <div class="card-header"><h3>Change Password — ${esc(state.user.full_name)}</h3></div>
      <div class="card-body">
        <form id="chg-pw-form" novalidate autocomplete="off">
          ${FG_PASSWORD.fieldHtml('cp-cur', 'current_password', 'Current Password', 'Enter current password', 'current-password')}
          <div class="form-grid">
            ${FG_PASSWORD.fieldHtml('cp-new', 'new_password', 'New Password', 'Create strong password')}
            ${FG_PASSWORD.fieldHtml('cp-new2', 'confirm_new_password', 'Confirm New Password', 'Repeat new password')}
          </div>
          ${FG_PASSWORD.checklistHtml('cp')}
          <button class="btn btn-primary" type="submit" style="width:100%;padding:10px;">Update Password &amp; Rotate Session</button>
        </form>
      </div>
    </div>
  `;
  FG_PASSWORD.bindToggles(container);
  const check = FG_PASSWORD.bindLive({
    prefix: 'cp',
    pwId: 'cp-new',
    confirmId: 'cp-new2',
    getEmail: () => state.user.email || '',
    getName: () => state.user.full_name || '',
  });
  document.getElementById('chg-pw-form').onsubmit = async (e) => {
    e.preventDefault();
    const d = formToObj('chg-pw-form');
    if (!d.current_password) { toast('Please enter your current password.', 'error'); return; }
    if (!check().allValid) { toast('Please satisfy every password requirement before updating.', 'error'); return; }
    const res = await api('/auth/change-password', { method: 'POST', body: d });
    if (res.access_token) {
      state.token = res.access_token;
      localStorage.setItem('fg_token', state.token);
    }
    state.user.password_policy_update_required = false;
    toast(res.message);
    renderAccountPassword(container);
  };
}

// ---------------- Boot with Strict Protected-Route Gate ----------------
const PROTECTED_PATHS = ['/admin', '/dashboard', '/students', '/learners', '/enquiries', '/instructors', '/vehicles', '/fleet', '/payments', '/finance', '/reports', '/parent', '/learner', '/scheduling', '/progress', '/licence', '/settings', '/audit'];

(async function init() {
  const path = window.location.pathname.toLowerCase();
  const isProtectedPath = PROTECTED_PATHS.some(p => path === p || path.startsWith(p + '/'));

  if (state.token) {
    try {
      await bootShell();
      return;
    } catch {
      localStorage.removeItem('fg_token');
      state.token = null;
      state.user = null;
    }
  }
  if (isProtectedPath) {
    history.replaceState(null, '', '/login');
    renderAuth('login');
    toast('Please sign in to access that page.', 'warn');
    return;
  }
  renderAuth(path === '/register' ? 'register' : 'login');
})();
