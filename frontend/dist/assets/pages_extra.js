// Modules D (Mock Tests), E (Licence & RTO), F (Fleet & Breakdowns), G (Finance/GST/Payouts), Settings & Learner/Parent Extras
window.FG_PAGES = {
  // ---------------- Module D: Interactive Theory & Mock Tests ----------------
  async renderMockTests(container, tab = 'tests') {
    const isStaff = ['admin', 'staff'].includes(state.user.role);
    const [tests, results, questions] = await Promise.all([
      api('/mock-tests'),
      api('/mock-tests/results'),
      ['admin', 'staff', 'instructor'].includes(state.user.role) ? api('/mock-tests/questions') : Promise.resolve([]),
    ]);

    container.innerHTML = `
      <div class="page-head">
        <div><h2>Theory &amp; Mock Tests</h2><p>Interactive Indian road-signs &amp; traffic-rules exam practice with timer and readiness tracking.</p></div>
        ${isStaff ? `<button class="btn btn-primary" onclick="FG_PAGES.openAddQuestionModal()">${FG_ICONS.plus} Add Question</button>` : ''}
      </div>
      ${['admin', 'staff', 'instructor'].includes(state.user.role) ? `
        <div class="tabs">
          <button class="tab-btn ${tab === 'tests' ? 'active' : ''}" onclick="FG_PAGES.renderMockTests(document.getElementById('page-content'),'tests')">Tests &amp; History (${results.length})</button>
          <button class="tab-btn ${tab === 'bank' ? 'active' : ''}" onclick="FG_PAGES.renderMockTests(document.getElementById('page-content'),'bank')">Question Bank (${questions.length})</button>
        </div>` : ''}
      ${tab === 'bank' ? `
        <div class="card"><div class="table-wrap"><table>
          <thead><tr><th>Category</th><th>Question</th><th>Answer</th><th>Action</th></tr></thead>
          <tbody>${questions.map(q => `
            <tr>
              <td><span class="badge badge-navy">${esc(q.category.replace('_',' '))}</span>${q.sign_code ? `<div style="font-size:10.5px;color:#059669;">Sign: ${esc(q.sign_code)}</div>` : ''}</td>
              <td><strong>${esc(q.question_text)}</strong><div style="font-size:11.5px;color:#64748b;">A: ${esc(q.option_a)} | B: ${esc(q.option_b)} | C: ${esc(q.option_c)} | D: ${esc(q.option_d)}</div></td>
              <td><span class="badge badge-green">${esc(q.correct_option)}</span></td>
              <td>${state.user.role === 'admin' ? `<button class="btn btn-danger btn-sm" onclick="FG_PAGES.deleteQuestion(${q.id})">Delete</button>` : '—'}</td>
            </tr>`).join('')}</tbody>
        </table></div></div>
      ` : `
      <div class="grid-3">
        ${tests.map(t => `
          <div class="card" style="margin-bottom:0;">
            <div class="card-body">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <span class="badge badge-navy">${esc(t.category.replace('_', ' '))}</span>
                ${t.last_score !== null ? `<span class="badge ${t.last_passed ? 'badge-green' : 'badge-amber'}">Last: ${t.last_score}% ${t.last_passed ? 'Pass' : 'Retry'}</span>` : '<span class="badge badge-slate">Not attempted</span>'}
              </div>
              <h3 style="font-size:15.5px;color:#0f2544;margin-bottom:6px;">${esc(t.title)}</h3>
              <p style="font-size:12.5px;color:#64748b;margin-bottom:14px;">${esc(t.description || '')}</p>
              <div style="display:flex;justify-content:space-between;font-size:12px;color:#475569;margin-bottom:14px;">
                <span><strong>${t.question_count}</strong> Questions</span>
                <span><strong>${t.duration_minutes}</strong> Min Timer</span>
                <span>Pass: <strong>${t.pass_percentage}%</strong></span>
              </div>
              <button class="btn btn-emerald" style="width:100%;" onclick="FG_PAGES.startQuiz(${t.id})">Start Practice Test</button>
            </div>
          </div>
        `).join('')}
      </div>

      <div class="card">
        <div class="card-header"><h3>Test History &amp; LL Readiness</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Learner</th><th>Mock Test</th><th>Score</th><th>Result</th><th>Time</th><th>Readiness</th></tr></thead>
            <tbody>
              ${results.length ? results.map(r => `
                <tr>
                  <td><strong>${esc(r.learner_name)}</strong></td>
                  <td>${esc(r.mock_test_title)}</td>
                  <td><strong>${r.correct_answers}/${r.total_questions}</strong> (${r.score_percentage}%)</td>
                  <td><span class="badge ${r.passed ? 'badge-green' : 'badge-red'}">${r.passed ? 'Passed' : 'Failed'}</span></td>
                  <td>${Math.floor(r.time_taken_seconds / 60)}m ${r.time_taken_seconds % 60}s</td>
                  <td><span class="badge ${r.score_percentage >= 80 ? 'badge-green' : r.passed ? 'badge-amber' : 'badge-red'}">${r.score_percentage >= 80 ? 'Ready for RTO' : r.passed ? 'Practice More' : 'Needs Revision'}</span></td>
                </tr>`).join('') : '<tr><td colspan="6"><div class="empty-state">No mock test attempts yet.</div></td></tr>'}
            </tbody>
          </table>
        </div>
      </div>`}
    `;
  },

  async deleteQuestion(qid) {
    confirmDialog('Delete Question?', 'Remove this question from active mock tests?', async () => {
      await api(`/mock-tests/questions/${qid}`, { method: 'DELETE' });
      toast('Question removed.');
      FG_PAGES.renderMockTests(document.getElementById('page-content'), 'bank');
    }, true);
  },

  async startQuiz(testId) {
    const data = await api(`/mock-tests/${testId}/start`, { method: 'POST' });
    const content = document.getElementById('page-content');
    let idx = 0;
    const answers = {};
    let secsLeft = data.duration_minutes * 60;
    const totalSecs = secsLeft;

    if (window._quizTimer) clearInterval(window._quizTimer);
    window._quizTimer = setInterval(() => {
      secsLeft--;
      const el = document.getElementById('quiz-timer');
      if (el) el.textContent = `${String(Math.floor(secsLeft / 60)).padStart(2, '0')}:${String(secsLeft % 60).padStart(2, '0')}`;
      if (secsLeft <= 0) {
        clearInterval(window._quizTimer);
        submit();
      }
    }, 1000);

    const renderQ = () => {
      const q = data.questions[idx];
      const opts = [['A', q.option_a], ['B', q.option_b], ['C', q.option_c], ['D', q.option_d]];
      content.innerHTML = `
        <div class="quiz-card">
          <div class="page-head">
            <div><h2>${esc(data.title)}</h2><p>Question ${idx + 1} of ${data.questions.length} · Pass mark ${data.pass_percentage}%</p></div>
            <div style="display:flex;gap:10px;align-items:center;">
              <span class="timer-badge" id="quiz-timer">${String(Math.floor(secsLeft / 60)).padStart(2, '0')}:${String(secsLeft % 60).padStart(2, '0')}</span>
              <button class="btn btn-outline btn-sm" onclick="clearInterval(window._quizTimer);navigate('mock_tests');">Exit</button>
            </div>
          </div>
          <div class="progress-track" style="margin-bottom:16px;"><div class="progress-fill" style="width:${Math.round(((idx + 1) / data.questions.length) * 100)}%"></div></div>
          <div class="card">
            <div class="card-body">
              <span class="badge badge-navy" style="margin-bottom:10px;">${esc(q.category.replace('_', ' '))}</span>
              ${window.renderRoadSignSVG(q.sign_code)}
              <h3 style="font-size:17px;color:#0f2544;margin-bottom:18px;line-height:1.4;">${esc(q.question_text)}</h3>
              ${opts.map(([letter, text]) => `
                <div class="quiz-option ${answers[q.id] === letter ? 'selected' : ''}" data-opt="${letter}">
                  <span class="opt-letter">${letter}</span>
                  <span>${esc(text)}</span>
                </div>`).join('')}
              <div style="display:flex;justify-content:space-between;margin-top:20px;">
                <button class="btn btn-outline" ${idx === 0 ? 'disabled' : ''} id="q-prev">Previous</button>
                ${idx < data.questions.length - 1
                  ? `<button class="btn btn-primary" id="q-next">Next Question</button>`
                  : `<button class="btn btn-emerald" id="q-submit">Submit &amp; Score Test</button>`}
              </div>
            </div>
          </div>
        </div>
      `;
      content.querySelectorAll('.quiz-option').forEach(el => {
        el.onclick = () => { answers[q.id] = el.dataset.opt; renderQ(); };
      });
      const prev = document.getElementById('q-prev');
      if (prev) prev.onclick = () => { if (idx > 0) { idx--; renderQ(); } };
      const next = document.getElementById('q-next');
      if (next) next.onclick = () => { idx++; renderQ(); };
      const sub = document.getElementById('q-submit');
      if (sub) sub.onclick = () => submit();
    };

    const submit = async () => {
      clearInterval(window._quizTimer);
      const res = await api(`/mock-tests/${testId}/submit`, {
        method: 'POST',
        body: { answers, time_taken_seconds: totalSecs - secsLeft },
      });
      content.innerHTML = `
        <div class="quiz-card">
          <div class="card">
            <div class="card-body" style="text-align:center;padding:30px;">
              <div style="font-size:42px;font-weight:800;color:${res.passed ? '#059669' : '#dc2626'};">${res.score_percentage}%</div>
              <h2 style="color:#0f2544;margin:6px 0;">${res.passed ? 'Congratulations — You Passed!' : 'Keep Practicing!'}</h2>
              <p style="color:#64748b;margin-bottom:16px;">${res.correct_answers} of ${res.total_questions} correct · <strong>${esc(res.readiness_label)}</strong></p>
              <button class="btn btn-primary" onclick="navigate('mock_tests')">Back to Mock Tests</button>
            </div>
          </div>
          <div class="card">
            <div class="card-header"><h3>Answer Review &amp; Explanations</h3></div>
            <div class="card-body">
              ${res.review.map((r, i) => `
                <div style="padding:12px;border:1px solid ${r.is_correct ? '#a7f3d0' : '#fecaca'};background:${r.is_correct ? '#ecfdf5' : '#fef2f2'};border-radius:8px;margin-bottom:10px;">
                  <div style="font-weight:600;color:#0f2544;margin-bottom:4px;">${i + 1}. ${esc(r.question_text)}</div>
                  <div style="font-size:12.5px;">Your answer: <strong>${r.chosen || '—'}</strong> · Correct: <strong>${r.correct_option}</strong></div>
                  ${r.explanation ? `<div style="font-size:12px;color:#475569;margin-top:4px;">${esc(r.explanation)}</div>` : ''}
                </div>`).join('')}
            </div>
          </div>
        </div>
      `;
    };
    renderQ();
  },

  openAddQuestionModal() {
    openModal('Add Question to Bank', `
      <form id="q-form">
        <div class="form-grid">
          <div class="form-group"><label>Category</label><select class="form-control" name="category"><option value="road_signs">Road Signs</option><option value="traffic_rules">Traffic Rules</option><option value="safety">Safety</option><option value="penalties">Penalties</option></select></div>
          <div class="form-group"><label>Road Sign Graphic (Optional)</label><select class="form-control" name="sign_code"><option value="">None</option><option value="STOP">STOP</option><option value="NO_PARKING">No Parking</option><option value="NO_ENTRY">No Entry</option><option value="U_TURN_PROHIBITED">No U-Turn</option><option value="SCHOOL_AHEAD">School Ahead</option><option value="SPEED_LIMIT_40">Speed Limit 40</option><option value="GIVE_WAY">Give Way</option><option value="HORN_PROHIBITED">Horn Prohibited</option></select></div>
          <div class="form-group full"><label>Question</label><textarea class="form-control" name="question_text" rows="2" required></textarea></div>
          <div class="form-group"><label>Option A</label><input class="form-control" name="option_a" required/></div>
          <div class="form-group"><label>Option B</label><input class="form-control" name="option_b" required/></div>
          <div class="form-group"><label>Option C</label><input class="form-control" name="option_c" required/></div>
          <div class="form-group"><label>Option D</label><input class="form-control" name="option_d" required/></div>
          <div class="form-group"><label>Correct Option</label><select class="form-control" name="correct_option"><option>A</option><option>B</option><option>C</option><option>D</option></select></div>
          <div class="form-group"><label>Explanation</label><input class="form-control" name="explanation"/></div>
        </div>
      </form>
    `, async () => {
      const data = formToObj('q-form');
      if (!data.sign_code) delete data.sign_code;
      await api('/mock-tests/questions', { method: 'POST', body: data });
      toast('Question added to mock test bank!');
      closeModal();
      navigate('mock_tests');
    }, 'Save Question');
  },

  // ---------------- Module E: Licence & RTO Management ----------------
  async renderLicence(container, stageFilter = '') {
    const [records, alerts, vehicles] = await Promise.all([
      api(`/licence/records${stageFilter ? '?stage=' + stageFilter : ''}`),
      ['admin', 'staff'].includes(state.user.role) ? api('/licence/alerts/expiring') : Promise.resolve([]),
      ['admin', 'staff'].includes(state.user.role) ? api('/fleet/vehicles') : Promise.resolve([]),
    ]);
    const isStaff = ['admin', 'staff'].includes(state.user.role);
    const stages = [
      ['', 'All'],
      ['docs_collected', 'Docs Collected'],
      ['ll_applied', 'LL Applied'],
      ['ll_issued', 'LL Issued'],
      ['eligible_for_test', 'Eligible (30d+)'],
      ['test_booked', 'Test Booked'],
      ['retest_needed', 'Retest'],
      ['dl_obtained', 'DL Obtained'],
    ];

    container.innerHTML = `
      <div class="page-head">
        <div><h2>Licence &amp; RTO Tracking</h2><p>Internal tracker from documents to DL. Enforces 30-day wait after LL &amp; 6-month expiry alerts.</p></div>
      </div>
      ${alerts.length ? `
        <div class="alert-banner amber">
          <div><strong>Expiry Alert:</strong> ${alerts.length} Learner's Licence(s) expire soon — ${alerts.map(a => `${esc(a.learner_name)} (${a.days_remaining}d left)`).join(', ')}</div>
        </div>` : ''}
      <div class="pipeline">
        ${stages.map(([k, lbl]) => `<button class="stage-pill ${stageFilter === k ? 'active' : ''}" onclick="FG_PAGES.renderLicence(document.getElementById('page-content'),'${k}')">${lbl}</button>`).join('')}
      </div>
      <div class="card">
        <div class="table-wrap">
          <table>
            <thead><tr><th>Learner</th><th>Stage</th><th>Docs</th><th>LL Issue / Expiry</th><th>Eligible Test</th><th>Practice Car</th><th>Attempts / Actions</th></tr></thead>
            <tbody>
              ${records.length ? records.map(r => {
                const lastTest = r.tests && r.tests[0];
                return `<tr>
                  <td><strong>${esc(r.learner_name)}</strong><div style="font-size:11.5px;color:#64748b;">${esc(r.rto_office)}</div></td>
                  <td><span class="badge ${r.stage === 'dl_obtained' ? 'badge-green' : r.stage === 'retest_needed' ? 'badge-red' : r.stage === 'eligible_for_test' ? 'badge-navy' : 'badge-amber'}" style="text-transform:none;">${esc({
                    docs_collected: 'Docs Collected',
                    ll_applied: 'LL Applied',
                    ll_issued: 'LL Issued',
                    eligible_for_test: 'Eligible (30d+)',
                    test_booked: 'Test Booked',
                    retest_needed: 'Retest Needed',
                    dl_obtained: 'DL Obtained',
                  }[r.stage] || r.stage.replaceAll('_', ' '))}</span></td>
                  <td><span class="badge ${r.doc_verification_status === 'verified' ? 'badge-green' : 'badge-amber'}">${esc(r.doc_verification_status)}</span></td>
                  <td>
                    ${r.ll_issue_date ? `<div>${r.ll_issue_date}</div><div style="font-size:11.5px;color:${r.expiring_soon ? '#dc2626' : '#64748b'};font-weight:${r.expiring_soon ? '700' : '400'};">Exp: ${r.ll_expiry_date} ${r.expiring_soon ? `(${r.days_to_expiry}d!)` : ''}</div>` : '<span style="color:#94a3b8;">Not issued</span>'}
                  </td>
                  <td>${r.eligible_test_date || '—'}</td>
                  <td>${r.preferred_vehicle_code ? `<span class="badge badge-navy">${esc(r.preferred_vehicle_code)}</span>` : '—'}</td>
                  <td>
                    ${r.dl_number ? `<div style="font-size:12px;font-weight:700;color:#059669;">DL: ${esc(r.dl_number)}</div>` : ''}
                    ${lastTest ? `<div style="font-size:11.5px;margin-bottom:4px;">Attempt #${lastTest.attempt_number}: ${lastTest.test_date} · <strong>${lastTest.result}</strong> ${lastTest.used_preferred_vehicle ? '(practice car)' : ''}</div>` : ''}
                    ${isStaff ? `
                      <div class="btn-group">
                        <button class="btn btn-outline btn-sm" onclick='FG_PAGES.openUpdateLicenceModal(${JSON.stringify(r).replace(/'/g, "&#39;")})'>Update LL</button>
                        ${r.stage !== 'dl_obtained' && r.ll_issue_date ? `<button class="btn btn-primary btn-sm" onclick='FG_PAGES.openBookRTOModal(${JSON.stringify(r).replace(/'/g, "&#39;")}, ${JSON.stringify(vehicles.filter(v => v.status !== "breakdown")).replace(/'/g, "&#39;")})'>Book RTO Test</button>` : ''}
                        ${lastTest && lastTest.result === 'pending' ? `<button class="btn btn-emerald btn-sm" onclick="FG_PAGES.openRTOResultModal(${lastTest.id})">Record Result</button>` : ''}
                      </div>` : ''}
                  </td>
                </tr>`;
              }).join('') : '<tr><td colspan="7"><div class="empty-state">No licence records in this stage.</div></td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
  },

  openUpdateLicenceModal(rec) {
    openModal(`Update Licence — ${rec.learner_name}`, `
      <form id="lic-form">
        <div class="form-grid">
          <div class="form-group"><label>Doc Verification</label><select class="form-control" name="doc_verification_status"><option value="pending" ${rec.doc_verification_status === 'pending' ? 'selected' : ''}>Pending</option><option value="verified" ${rec.doc_verification_status === 'verified' ? 'selected' : ''}>Verified</option><option value="rejected" ${rec.doc_verification_status === 'rejected' ? 'selected' : ''}>Rejected</option></select></div>
          <div class="form-group"><label>LL Application No</label><input class="form-control" name="ll_application_no" value="${esc(rec.ll_application_no || '')}"/></div>
          <div class="form-group"><label>LL Number</label><input class="form-control" name="ll_number" value="${esc(rec.ll_number || '')}"/></div>
          <div class="form-group"><label>LL Issue Date (auto-sets 6mo expiry)</label><input class="form-control" type="date" name="ll_issue_date" value="${rec.ll_issue_date || ''}"/></div>
          <div class="form-group full"><label>Notes</label><textarea class="form-control" name="notes" rows="2">${esc(rec.notes || '')}</textarea></div>
        </div>
      </form>
    `, async () => {
      const data = formToObj('lic-form');
      if (!data.ll_issue_date) delete data.ll_issue_date;
      await api(`/licence/records/${rec.id}`, { method: 'PATCH', body: data });
      toast('Licence record updated!');
      closeModal();
      FG_PAGES.renderLicence(document.getElementById('page-content'));
    });
  },

  openBookRTOModal(rec, vehicles) {
    openModal(`Book RTO Driving Test — ${rec.learner_name}`, `
      <div class="alert-banner navy">Earliest eligible date (30-day rule): <strong>${rec.eligible_test_date || '—'}</strong> · LL expires: <strong>${rec.ll_expiry_date || '—'}</strong></div>
      <form id="rto-form">
        <div class="form-grid">
          <div class="form-group"><label>Test Date</label><input class="form-control" type="date" name="test_date" value="${rec.eligible_test_date > todayStr() ? rec.eligible_test_date : todayStr()}" required/></div>
          <div class="form-group"><label>Time Slot</label><input class="form-control" name="test_slot" value="09:30 AM"/></div>
          <div class="form-group full">
            <label>Assign Test-Day Vehicle (defaults to learner's practice car)</label>
            <select class="form-control" name="assigned_vehicle_id">
              <option value="">Auto-assign practice car (${esc(rec.preferred_vehicle_code || 'Any')})</option>
              ${vehicles.map(v => `<option value="${v.id}" ${v.id === rec.preferred_vehicle_id ? 'selected' : ''}>${v.vehicle_code} — ${v.make_model} (${v.registration_no})${v.id === rec.preferred_vehicle_id ? ' ★ Practice Car' : ''}</option>`).join('')}
            </select>
          </div>
        </div>
      </form>
    `, async () => {
      const data = formToObj('rto-form');
      data.licence_record_id = rec.id;
      if (!data.assigned_vehicle_id) delete data.assigned_vehicle_id;
      else data.assigned_vehicle_id = Number(data.assigned_vehicle_id);
      const res = await api('/licence/rto-tests', { method: 'POST', body: data });
      toast(`RTO Test booked (Attempt #${res.attempt_number})${res.used_preferred_vehicle ? ' with practice car!' : ''}`);
      closeModal();
      FG_PAGES.renderLicence(document.getElementById('page-content'));
    }, 'Book Test');
  },

  openRTOResultModal(testId) {
    openModal('Record RTO Test Result', `
      <form id="res-form">
        <div class="form-grid">
          <div class="form-group"><label>Result</label><select class="form-control" name="result"><option value="passed">Passed — Issue DL</option><option value="failed">Failed — Schedule Retest</option><option value="absent">Absent</option></select></div>
          <div class="form-group"><label>DL Number (if passed)</label><input class="form-control" name="dl_number" placeholder="MH12-2026-DL..."/></div>
          <div class="form-group"><label>Extra Lessons Recommended (if failed)</label><input class="form-control" type="number" name="extra_lessons_recommended" value="0" min="0" max="15"/></div>
          <div class="form-group full"><label>Examiner Notes</label><textarea class="form-control" name="examiner_notes" rows="2"></textarea></div>
        </div>
        <p style="font-size:12px;color:#64748b;">On Pass: learner automatically receives a review request &amp; next-course offer. On Fail: admin/staff gets a retest follow-up alert.</p>
      </form>
    `, async () => {
      const data = formToObj('res-form');
      data.extra_lessons_recommended = Number(data.extra_lessons_recommended || 0);
      const res = await api(`/licence/rto-tests/${testId}/result`, { method: 'PATCH', body: data });
      toast(res.result === 'passed' ? `Passed! Review requested & offered ${res.next_course_offered || 'next course'}.` : 'Result recorded. Retest workflow triggered.');
      closeModal();
      FG_PAGES.renderLicence(document.getElementById('page-content'));
    }, 'Save Result');
  },

  // ---------------- Module F: Fleet & Breakdown Management ----------------
  async renderFleet(container, tab = 'vehicles') {
    const [vehicles, maint, fuel, fines] = await Promise.all([
      api('/fleet/vehicles'),
      ['admin', 'staff'].includes(state.user.role) ? api('/fleet/maintenance') : Promise.resolve([]),
      ['admin', 'staff'].includes(state.user.role) ? api('/fleet/fuel') : Promise.resolve([]),
      api('/fleet/fines'),
    ]);
    const isStaff = ['admin', 'staff'].includes(state.user.role);
    const broken = vehicles.filter(v => v.status === 'breakdown' || v.status === 'maintenance').length;
    const dueAlerts = vehicles.reduce((s, v) => s + v.alerts.length, 0);

    container.innerHTML = `
      <div class="page-head">
        <div><h2>Fleet Management (${vehicles.length} Vehicles)</h2><p>12 dual-control cars &amp; 6 scooters — papers, breakdowns, fuel &amp; fine traceability.</p></div>
        <div class="btn-group">
          ${state.user.role === 'admin' ? `<button class="btn btn-emerald btn-sm" onclick="FG_PAGES.openAddVehicleModal()">+ Add Vehicle</button>` : ''}
          ${isStaff ? `<button class="btn btn-outline btn-sm" onclick='FG_PAGES.openFuelModal(${JSON.stringify(vehicles).replace(/'/g, "&#39;")})'>+ Log Fuel</button>` : ''}
          ${isStaff ? `<button class="btn btn-outline btn-sm" onclick='FG_PAGES.openMaintModal(${JSON.stringify(vehicles).replace(/'/g, "&#39;")})'>+ Log Service</button>` : ''}
          ${isStaff ? `<button class="btn btn-primary btn-sm" onclick='FG_PAGES.openFineModal(${JSON.stringify(vehicles).replace(/'/g, "&#39;")})'>+ Record Traffic Fine</button>` : ''}
        </div>
      </div>
      ${dueAlerts > 0 ? `<div class="alert-banner amber"><strong>${dueAlerts} Document / Service Alerts</strong> across your fleet (Insurance, PUC, Fitness, or periodic service due within 30 days).</div>` : ''}
      ${broken > 0 ? `<div class="alert-banner red"><strong>${broken} Vehicle(s) Currently Unavailable</strong> (breakdown or maintenance).</div>` : ''}
      <div class="tabs">
        <button class="tab-btn ${tab === 'vehicles' ? 'active' : ''}" onclick="FG_PAGES.renderFleet(document.getElementById('page-content'),'vehicles')">Vehicles (${vehicles.length})</button>
        <button class="tab-btn ${tab === 'maintenance' ? 'active' : ''}" onclick="FG_PAGES.renderFleet(document.getElementById('page-content'),'maintenance')">Service &amp; Breakdowns (${maint.length})</button>
        <button class="tab-btn ${tab === 'fuel' ? 'active' : ''}" onclick="FG_PAGES.renderFleet(document.getElementById('page-content'),'fuel')">Fuel Logs (${fuel.length})</button>
        <button class="tab-btn ${tab === 'fines' ? 'active' : ''}" onclick="FG_PAGES.renderFleet(document.getElementById('page-content'),'fines')">Traffic Fines (${fines.length})</button>
      </div>
      <div id="fleet-tab-body"></div>
    `;

    const body = document.getElementById('fleet-tab-body');
    if (tab === 'vehicles') {
      body.innerHTML = `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>Code</th><th>Vehicle</th><th>Status</th><th>Insurance / PUC</th><th>Breakdowns</th><th>Running Cost</th><th>Actions</th></tr></thead>
        <tbody>${vehicles.map(v => `
          <tr>
            <td style="white-space:nowrap;"><strong>${esc(v.vehicle_code)}</strong><div style="font-size:11px;color:#64748b;white-space:nowrap;">${esc(v.registration_no)}</div></td>
            <td>${esc(v.make_model)}<div style="font-size:11px;color:#64748b;">${v.vehicle_type} ${v.dual_control ? '· Dual-control' : ''} · ${esc(v.fuel_type)}</div></td>
            <td><span class="badge ${v.status === 'available' ? 'badge-green' : v.status === 'breakdown' ? 'badge-red' : 'badge-amber'}">${esc(v.status)}</span></td>
            <td>
              <div style="font-size:12px;">Ins: ${v.insurance_expiry || '—'} · PUC: ${v.puc_expiry || '—'}</div>
              ${v.alerts.length ? `<div style="margin-top:3px;">${v.alerts.map(a => `<span class="badge badge-amber" style="font-size:10.5px;">${esc(a)}</span>`).join(' ')}</div>` : ''}
            </td>
            <td><span class="badge ${v.breakdown_count >= 2 ? 'badge-red' : 'badge-slate'}">${v.breakdown_count}</span></td>
            <td><strong>₹${Math.round(v.total_running_cost).toLocaleString('en-IN')}</strong><div style="font-size:11px;color:#64748b;">Fuel ₹${Math.round(v.fuel_cost)} · Maint ₹${Math.round(v.maintenance_cost)}</div></td>
            <td>
              <div class="btn-group">
                ${['available', 'in_use'].includes(v.status) ? `<button class="btn btn-danger btn-sm" onclick="FG_PAGES.openBreakdownModal(${v.id},'${esc(v.vehicle_code)}')">Breakdown</button>` : ''}
                ${isStaff && v.status !== 'available' ? `<button class="btn btn-emerald btn-sm" onclick="FG_PAGES.markVehicleAvailable(${v.id})">Mark Available</button>` : ''}
              </div>
            </td>
          </tr>`).join('')}</tbody>
      </table></div></div>`;
    } else if (tab === 'maintenance') {
      body.innerHTML = `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>Date</th><th>Vehicle</th><th>Type</th><th>Description</th><th>Vendor</th><th>Cost</th><th>Status</th></tr></thead>
        <tbody>${maint.map(m => `<tr><td>${m.service_date}</td><td><strong>${esc(m.vehicle_code)}</strong></td><td><span class="badge ${m.record_type === 'breakdown' ? 'badge-red' : 'badge-navy'}">${esc(m.record_type)}</span></td><td>${esc(m.description)}</td><td>${esc(m.vendor || '—')}</td><td><strong>₹${Math.round(m.cost).toLocaleString('en-IN')}</strong></td><td><span class="badge ${m.status === 'completed' ? 'badge-green' : 'badge-amber'}">${esc(m.status)}</span></td></tr>`).join('')}</tbody>
      </table></div></div>`;
    } else if (tab === 'fuel') {
      body.innerHTML = `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>Date</th><th>Vehicle</th><th>Liters</th><th>Cost</th><th>Station</th></tr></thead>
        <tbody>${fuel.map(f => `<tr><td>${f.fill_date}</td><td><strong>${esc(f.vehicle_code)}</strong></td><td>${f.liters} L</td><td><strong>₹${Math.round(f.cost).toLocaleString('en-IN')}</strong></td><td>${esc(f.station || '—')}</td></tr>`).join('')}</tbody>
      </table></div></div>`;
    } else {
      body.innerHTML = `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>Date &amp; Time</th><th>Vehicle</th><th>Challan / Violation</th><th>Traced Instructor</th><th>Amount</th><th>Status</th><th>Action</th></tr></thead>
        <tbody>${fines.map(f => `<tr><td>${f.violation_date}<div style="font-size:11px;color:#64748b;">${esc(f.incident_clock || '')}</div></td><td><strong>${esc(f.vehicle_code)}</strong></td><td><strong>${esc(f.violation_type)}</strong><div style="font-size:11px;color:#64748b;">${esc(f.challan_number || '')}</div></td><td><span class="badge badge-navy">${esc(f.instructor_name)}</span>${f.lesson_id ? `<div style="font-size:10.5px;color:#64748b;">Lesson #${f.lesson_id}</div>` : ''}</td><td><strong>₹${Math.round(f.amount).toLocaleString('en-IN')}</strong></td><td><span class="badge ${f.status === 'paid' ? 'badge-green' : 'badge-red'}">${esc(f.status)}</span></td><td>${isStaff && f.status !== 'paid' ? `<button class="btn btn-emerald btn-sm" onclick="FG_PAGES.markFinePaid(${f.id})">Mark Paid</button>` : '—'}</td></tr>`).join('')}</tbody>
      </table></div></div>`;
    }
  },

  async markFinePaid(fineId) {
    await api(`/fleet/fines/${fineId}/status?status=paid`, { method: 'PATCH' });
    toast('Traffic fine marked as paid.');
    FG_PAGES.renderFleet(document.getElementById('page-content'), 'fines');
  },

  openAddVehicleModal() {
    openModal('Add Vehicle to Fleet', `
      <form id="veh-form"><div class="form-grid">
        <div class="form-group"><label>Vehicle Code</label><input class="form-control" name="vehicle_code" placeholder="CAR-13" required/></div>
        <div class="form-group"><label>Registration No</label><input class="form-control" name="registration_no" placeholder="MH-12-FG-9999" required/></div>
        <div class="form-group"><label>Type</label><select class="form-control" name="vehicle_type"><option value="car">Car</option><option value="scooter">Scooter</option></select></div>
        <div class="form-group"><label>Make &amp; Model</label><input class="form-control" name="make_model" placeholder="Maruti Suzuki Swift" required/></div>
        <div class="form-group"><label>Year</label><input class="form-control" type="number" name="year" value="2025"/></div>
        <div class="form-group"><label>Fuel Type</label><select class="form-control" name="fuel_type"><option value="petrol">Petrol</option><option value="cng">CNG</option><option value="ev">Electric</option></select></div>
        <div class="form-group"><label>Insurance Expiry</label><input class="form-control" type="date" name="insurance_expiry"/></div>
        <div class="form-group"><label>PUC Expiry</label><input class="form-control" type="date" name="puc_expiry"/></div>
        <div class="form-group full"><label class="checkbox-row"><input type="checkbox" name="dual_control" checked/> Dual-control fitted</label></div>
      </div></form>
    `, async () => {
      const f = document.getElementById('veh-form');
      const d = formToObj('veh-form');
      d.year = Number(d.year || 2025);
      d.dual_control = f.querySelector('[name="dual_control"]').checked;
      if (!d.insurance_expiry) delete d.insurance_expiry;
      if (!d.puc_expiry) delete d.puc_expiry;
      await api('/fleet/vehicles', { method: 'POST', body: d });
      toast('Vehicle added to fleet!'); closeModal();
      FG_PAGES.renderFleet(document.getElementById('page-content'), 'vehicles');
    }, 'Add Vehicle');
  },

  async markVehicleAvailable(id) {
    await api(`/fleet/vehicles/${id}/status?status=available`, { method: 'PATCH' });
    toast('Vehicle marked available.');
    FG_PAGES.renderFleet(document.getElementById('page-content'));
  },

  openBreakdownModal(vehicleId, code) {
    openModal(`Report Breakdown — ${code}`, `
      <div class="alert-banner red">This immediately marks <strong>${esc(code)}</strong> unavailable, alerts Admin, and lists affected upcoming lessons for 1-click reassignment.</div>
      <form id="brk-form">
        <div class="form-group"><label>What happened?</label><input class="form-control" name="description" placeholder="e.g. Won't start at 6:15 AM — battery issue" required/></div>
        <div class="form-group"><label>Estimated Repair Cost (₹)</label><input class="form-control" type="number" name="estimated_cost" value="1500"/></div>
      </form>
    `, async () => {
      const data = formToObj('brk-form');
      data.estimated_cost = Number(data.estimated_cost || 0);
      const res = await api(`/fleet/vehicles/${vehicleId}/breakdown`, { method: 'POST', body: data });
      closeModal();
      if (res.affected_lessons && res.affected_lessons.length) {
        FG_PAGES.openReassignLessonsModal(res);
      } else {
        toast(`${code} marked breakdown. No upcoming lessons affected.`);
        FG_PAGES.renderFleet(document.getElementById('page-content'));
      }
    }, 'Report Breakdown');
  },

  openReassignLessonsModal(brkRes) {
    openModal(`Reassign Affected Lessons — ${brkRes.vehicle_code}`, `
      <div class="alert-banner amber"><strong>${brkRes.affected_lessons.length} upcoming lesson(s)</strong> were booked on ${esc(brkRes.vehicle_code)}. Reassign each to an available replacement — learners &amp; instructors are notified automatically!</div>
      ${brkRes.affected_lessons.map(l => `
        <div class="card" style="margin-bottom:10px;"><div class="card-body" style="padding:12px 14px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;">
          <div><strong>${esc(l.learner_name)}</strong><div style="font-size:12px;color:#64748b;">${l.scheduled_date} · ${l.start_time}–${l.end_time}</div></div>
          <div style="display:flex;gap:6px;align-items:center;">
            <select class="form-control" id="rep-${l.lesson_id}" style="width:210px;">
              ${l.available_replacements.map(c => `<option value="${c.id}">${c.vehicle_code} — ${c.make_model}</option>`).join('')}
            </select>
            <button class="btn btn-emerald btn-sm" onclick="FG_PAGES.doReassign(${l.lesson_id})">Reassign</button>
          </div>
        </div></div>`).join('')}
    `, null, 'Close');
  },

  async doReassign(lessonId) {
    const sel = document.getElementById(`rep-${lessonId}`);
    if (!sel || !sel.value) return;
    const res = await api(`/fleet/lessons/${lessonId}/reassign-vehicle`, { method: 'POST', body: { new_vehicle_id: Number(sel.value) } });
    toast(`Moved from ${res.old_vehicle_code} to ${res.new_vehicle_code} & learner notified!`);
    sel.closest('.card').style.opacity = '0.5';
    sel.disabled = true;
    FG_PAGES.renderFleet(document.getElementById('page-content'));
  },

  openFuelModal(vehicles) {
    openModal('Log Fuel Expense', `
      <form id="fuel-form"><div class="form-grid">
        <div class="form-group"><label>Vehicle</label><select class="form-control" name="vehicle_id">${vehicles.map(v => `<option value="${v.id}">${v.vehicle_code} — ${v.make_model}</option>`).join('')}</select></div>
        <div class="form-group"><label>Date</label><input class="form-control" type="date" name="fill_date" value="${todayStr()}" required/></div>
        <div class="form-group"><label>Liters</label><input class="form-control" type="number" step="0.1" name="liters" value="20" required/></div>
        <div class="form-group"><label>Cost (₹)</label><input class="form-control" type="number" name="cost" value="2080" required/></div>
        <div class="form-group full"><label>Station</label><input class="form-control" name="station" value="HP Petrol Pump, Pune"/></div>
      </div></form>
    `, async () => {
      const d = formToObj('fuel-form');
      d.vehicle_id = Number(d.vehicle_id); d.liters = Number(d.liters); d.cost = Number(d.cost);
      await api('/fleet/fuel', { method: 'POST', body: d });
      toast('Fuel log saved.'); closeModal(); FG_PAGES.renderFleet(document.getElementById('page-content'), 'fuel');
    });
  },

  openMaintModal(vehicles) {
    openModal('Log Service / Repair', `
      <form id="mnt-form"><div class="form-grid">
        <div class="form-group"><label>Vehicle</label><select class="form-control" name="vehicle_id">${vehicles.map(v => `<option value="${v.id}">${v.vehicle_code} — ${v.make_model}</option>`).join('')}</select></div>
        <div class="form-group"><label>Type</label><select class="form-control" name="record_type"><option value="service">Periodic Service</option><option value="repair">Repair</option><option value="inspection">Inspection</option></select></div>
        <div class="form-group"><label>Date</label><input class="form-control" type="date" name="service_date" value="${todayStr()}" required/></div>
        <div class="form-group"><label>Cost (₹)</label><input class="form-control" type="number" name="cost" value="2500" required/></div>
        <div class="form-group full"><label>Description</label><input class="form-control" name="description" required/></div>
        <div class="form-group full"><label class="checkbox-row"><input type="checkbox" name="mark_vehicle_available" checked/> Mark vehicle available after service</label></div>
      </div></form>
    `, async () => {
      const d = formToObj('mnt-form');
      d.vehicle_id = Number(d.vehicle_id); d.cost = Number(d.cost);
      d.mark_vehicle_available = document.querySelector('#mnt-form [name="mark_vehicle_available"]').checked;
      await api('/fleet/maintenance', { method: 'POST', body: d });
      toast('Maintenance record saved.'); closeModal(); FG_PAGES.renderFleet(document.getElementById('page-content'), 'maintenance');
    });
  },

  openFineModal(vehicles) {
    openModal('Record Traffic Fine (Auto-Traces Driver)', `
      <div class="alert-banner navy">Enter date &amp; time from the e-challan — FirstGear automatically matches the lesson log to trace the instructor driving the vehicle.</div>
      <form id="fine-form"><div class="form-grid">
        <div class="form-group"><label>Vehicle</label><select class="form-control" name="vehicle_id">${vehicles.map(v => `<option value="${v.id}">${v.vehicle_code} (${v.registration_no})</option>`).join('')}</select></div>
        <div class="form-group"><label>Violation Date</label><input class="form-control" type="date" name="violation_date" value="${todayStr()}" required/></div>
        <div class="form-group"><label>Time (HH:MM)</label><input class="form-control" type="time" name="incident_clock" value="07:20"/></div>
        <div class="form-group"><label>Amount (₹)</label><input class="form-control" type="number" name="amount" value="1000" required/></div>
        <div class="form-group full"><label>Violation Description</label><input class="form-control" name="violation_type" placeholder="e.g. Red Light Signal Jump" required/></div>
        <div class="form-group full"><label>Challan Number</label><input class="form-control" name="challan_number" placeholder="MH12-ECH-..."/></div>
      </div></form>
    `, async () => {
      const d = formToObj('fine-form');
      d.vehicle_id = Number(d.vehicle_id); d.amount = Number(d.amount);
      const res = await api('/fleet/fines', { method: 'POST', body: d });
      toast(`Fine recorded! Traced driver: ${res.traced_instructor_name || 'Unmatched'}`);
      closeModal(); FG_PAGES.renderFleet(document.getElementById('page-content'), 'fines');
    });
  },

  // ---------------- Module G: Fees, GST Invoices, Expenses & Payouts ----------------
  async renderFinance(container, tab = 'invoices') {
    const isAdminOrStaff = ['admin', 'staff'].includes(state.user.role);
    const [invoices, payouts, payments, expenses] = await Promise.all([
      api('/finance/invoices'),
      isAdminOrStaff || state.user.role === 'instructor' ? api('/finance/payouts') : Promise.resolve([]),
      isAdminOrStaff ? api('/finance/payments') : Promise.resolve([]),
      isAdminOrStaff ? api('/finance/expenses') : Promise.resolve([]),
    ]);
    const totalPending = invoices.reduce((s, i) => s + i.balance_due, 0);
    const totalCollected = invoices.reduce((s, i) => s + i.paid_amount, 0);
    const totalOpsExp = expenses.reduce((s, e) => s + e.amount, 0);

    container.innerHTML = `
      <div class="page-head">
        <div><h2>Fees, Invoices, Expenses &amp; Payouts</h2><p>GST configurable separately; pass-through Government RTO fees itemized apart from school fees.</p></div>
        ${isAdminOrStaff ? `<div class="btn-group">
          <button class="btn btn-outline btn-sm" onclick="FG_PAGES.openExpenseModal()">+ Log Expense</button>
          <button class="btn btn-outline btn-sm" onclick="FG_PAGES.remindDues()">${FG_ICONS.bell} Send Due Reminders</button>
          ${state.user.role === 'admin' ? `<button class="btn btn-emerald btn-sm" onclick="FG_PAGES.openPayoutCalcModal()">Calculate Instructor Payouts</button>` : ''}
        </div>` : ''}
      </div>
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Collected Fees</div><div class="kpi-val" style="color:#059669;">₹${Math.round(totalCollected).toLocaleString('en-IN')}</div><div class="kpi-sub">Across ${invoices.length} invoices</div></div>
        <div class="kpi-card"><div class="kpi-label">Outstanding Balance</div><div class="kpi-val" style="color:#b45309;">₹${Math.round(totalPending).toLocaleString('en-IN')}</div><div class="kpi-sub">${invoices.filter(i => i.status !== 'paid').length} pending/partial</div></div>
        <div class="kpi-card"><div class="kpi-label">Operational Expenses</div><div class="kpi-val">₹${Math.round(totalOpsExp).toLocaleString('en-IN')}</div><div class="kpi-sub">${expenses.length} recorded entries</div></div>
        <div class="kpi-card"><div class="kpi-label">GST Collected</div><div class="kpi-val">₹${Math.round(invoices.reduce((s, i) => s + i.gst_amount, 0)).toLocaleString('en-IN')}</div><div class="kpi-sub">Configurable in Settings</div></div>
      </div>
      <div class="tabs">
        <button class="tab-btn ${tab === 'invoices' ? 'active' : ''}" onclick="FG_PAGES.renderFinance(document.getElementById('page-content'),'invoices')">Invoices (${invoices.length})</button>
        ${isAdminOrStaff ? `<button class="tab-btn ${tab === 'payments' ? 'active' : ''}" onclick="FG_PAGES.renderFinance(document.getElementById('page-content'),'payments')">Payments &amp; Refunds (${payments.length})</button>` : ''}
        ${isAdminOrStaff ? `<button class="tab-btn ${tab === 'expenses' ? 'active' : ''}" onclick="FG_PAGES.renderFinance(document.getElementById('page-content'),'expenses')">Expenses (${expenses.length})</button>` : ''}
        ${isAdminOrStaff || state.user.role === 'instructor' ? `<button class="tab-btn ${tab === 'payouts' ? 'active' : ''}" onclick="FG_PAGES.renderFinance(document.getElementById('page-content'),'payouts')">Instructor Payouts (${payouts.length})</button>` : ''}
      </div>
      <div id="fin-body"></div>
    `;

    const body = document.getElementById('fin-body');
    if (tab === 'invoices') {
      body.innerHTML = `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>Invoice #</th><th>Learner</th><th>School Fee</th><th>GST</th><th>Govt Fee</th><th>Total</th><th>Paid / Due</th><th>Status</th><th>Actions</th></tr></thead>
        <tbody>${invoices.map(i => `
          <tr>
            <td><strong>${esc(i.invoice_number)}</strong><div style="font-size:11px;color:#64748b;">${i.issue_date}</div></td>
            <td>${esc(i.learner_name)}</td>
            <td>₹${Math.round(i.taxable_amount).toLocaleString('en-IN')}</td>
            <td>₹${Math.round(i.gst_amount).toLocaleString('en-IN')} <span style="font-size:10.5px;color:#64748b;">(${i.gst_rate}%)</span></td>
            <td>₹${Math.round(i.govt_fee_amount).toLocaleString('en-IN')}</td>
            <td><strong>₹${Math.round(i.total_amount).toLocaleString('en-IN')}</strong></td>
            <td><span style="color:#059669;font-weight:600;">₹${Math.round(i.paid_amount).toLocaleString('en-IN')}</span> / <span style="color:${i.balance_due > 0 ? '#b45309' : '#64748b'};font-weight:600;">₹${Math.round(i.balance_due).toLocaleString('en-IN')}</span></td>
            <td><span class="badge ${i.status === 'paid' ? 'badge-green' : i.status === 'partial' ? 'badge-amber' : 'badge-red'}">${esc(i.status)}</span></td>
            <td><div class="btn-group">
              <button class="btn btn-outline btn-sm" onclick="FG_PAGES.viewInvoice(${i.id})">View / Print</button>
              ${isAdminOrStaff && i.balance_due > 0 ? `<button class="btn btn-emerald btn-sm" onclick="FG_PAGES.openPayModal(${i.id},'${esc(i.invoice_number)}',${i.balance_due})">Record Pay</button>` : ''}
            </div></td>
          </tr>`).join('')}</tbody>
      </table></div></div>`;
    } else if (tab === 'payments') {
      body.innerHTML = `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>Date</th><th>Invoice</th><th>Learner</th><th>Method</th><th>Reference</th><th>Amount</th><th>Action</th></tr></thead>
        <tbody>${payments.length ? payments.map(p => `
          <tr>
            <td>${p.payment_date}</td>
            <td><strong>${esc(p.invoice_number)}</strong></td>
            <td>${esc(p.learner_name)}</td>
            <td><span class="badge badge-navy">${esc(p.payment_method)}</span></td>
            <td>${esc(p.reference_no || '—')}</td>
            <td style="font-weight:700;color:${p.amount < 0 ? '#dc2626' : '#059669'};">₹${Math.round(p.amount).toLocaleString('en-IN')}</td>
            <td>${state.user.role === 'admin' && p.amount > 0 ? `<button class="btn btn-outline btn-sm" onclick="FG_PAGES.openRefundModal(${p.id},${p.amount})">Refund</button>` : (p.amount < 0 ? '<span class="badge badge-red">Refund</span>' : '—')}</td>
          </tr>`).join('') : '<tr><td colspan="7"><div class="empty-state">No payments recorded yet.</div></td></tr>'}</tbody>
      </table></div></div>`;
    } else if (tab === 'expenses') {
      body.innerHTML = `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>Date</th><th>Category</th><th>Description</th><th>Vendor</th><th>Method</th><th>Amount</th><th>Action</th></tr></thead>
        <tbody>${expenses.length ? expenses.map(e => `
          <tr>
            <td>${e.expense_date}</td>
            <td><span class="badge badge-navy">${esc(e.category)}</span></td>
            <td><strong>${esc(e.description)}</strong></td>
            <td>${esc(e.vendor || '—')}</td>
            <td>${esc(e.payment_method.toUpperCase())}</td>
            <td><strong>₹${Math.round(e.amount).toLocaleString('en-IN')}</strong></td>
            <td>${state.user.role === 'admin' ? `<button class="btn btn-danger btn-sm" onclick="FG_PAGES.deleteExpense(${e.id})">Delete</button>` : '—'}</td>
          </tr>`).join('') : '<tr><td colspan="7"><div class="empty-state">No operational expenses yet. Click "+ Log Expense".</div></td></tr>'}</tbody>
      </table></div></div>`;
    } else {
      body.innerHTML = `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>Instructor</th><th>Period</th><th>Lessons</th><th>Hours Taught</th><th>Rate/Hr</th><th>Amount</th><th>Status</th><th>Action</th></tr></thead>
        <tbody>${payouts.length ? payouts.map(p => `
          <tr>
            <td><strong>${esc(p.instructor_name)}</strong></td>
            <td>${p.period_start} → ${p.period_end}</td>
            <td>${p.lessons_count}</td>
            <td><strong>${p.hours_taught} hrs</strong></td>
            <td>₹${p.hourly_rate}</td>
            <td><strong>₹${Math.round(p.total_amount).toLocaleString('en-IN')}</strong></td>
            <td><span class="badge ${p.status === 'paid' ? 'badge-green' : 'badge-amber'}">${esc(p.status)}</span></td>
            <td>${state.user.role === 'admin' && p.status !== 'paid' ? `<button class="btn btn-emerald btn-sm" onclick="FG_PAGES.markPayoutPaid(${p.id})">Mark Paid</button>` : (p.paid_date || '—')}</td>
          </tr>`).join('') : '<tr><td colspan="8"><div class="empty-state">No payouts calculated yet. Click "Calculate Instructor Payouts".</div></td></tr>'}</tbody>
      </table></div></div>`;
    }
  },

  async remindDues() {
    const res = await api('/finance/dues/remind', { method: 'POST' });
    toast(`Payment reminders sent to ${res.reminders_sent} learner(s)!`);
  },

  openPayModal(invId, invNo, due) {
    openModal(`Record Payment — ${invNo}`, `
      <div class="alert-banner amber">Remaining balance due: <strong>₹${due.toLocaleString('en-IN')}</strong></div>
      <form id="pay-form"><div class="form-grid">
        <div class="form-group"><label>Amount (₹)</label><input class="form-control" type="number" step="0.01" name="amount" value="${due}" required/></div>
        <div class="form-group"><label>Method</label><select class="form-control" name="payment_method"><option value="upi">UPI</option><option value="card">Card</option><option value="cash">Cash</option></select></div>
        <div class="form-group full"><label>Reference / UTR No.</label><input class="form-control" name="reference_no" placeholder="Optional UPI/POS ref"/></div>
      </div></form>
    `, async () => {
      const d = formToObj('pay-form');
      d.amount = Number(d.amount);
      await api(`/finance/invoices/${invId}/payments`, { method: 'POST', body: d });
      toast('Payment recorded!'); closeModal(); FG_PAGES.renderFinance(document.getElementById('page-content'));
    }, 'Save Payment');
  },

  async viewInvoice(invId) {
    const data = await api(`/finance/invoices/${invId}/print`);
    const i = data.invoice;
    openModal(`Invoice ${i.invoice_number}`, `
      <div class="invoice-paper">
        <div style="display:flex;justify-content:space-between;align-items:start;margin-bottom:18px;">
          <div>
            <h2 style="color:#0f2544;font-size:20px;">${esc(data.school.name)}</h2>
            <div style="font-size:12px;color:#64748b;">${esc(data.school.address)}</div>
            <div style="font-size:12px;color:#64748b;">${esc(data.school.phone)} · GSTIN: ${esc(data.school.gstin)}</div>
          </div>
          <div style="text-align:right;">
            <span class="badge ${i.status === 'paid' ? 'badge-green' : 'badge-amber'}">${esc(i.status.toUpperCase())}</span>
            <div style="font-weight:700;margin-top:4px;">${esc(i.invoice_number)}</div>
            <div style="font-size:12px;color:#64748b;">Issued: ${i.issue_date}</div>
          </div>
        </div>
        <div style="background:#f8fafc;padding:10px 14px;border-radius:8px;margin-bottom:14px;font-size:12.5px;">
          <strong>Bill To:</strong> ${esc(data.learner.name)} · ${esc(data.learner.phone)} ${data.learner.address ? `· ${esc(data.learner.address)}` : ''}
        </div>
        <div class="inv-row"><span>School Course Fee</span><strong>₹${i.course_fee.toLocaleString('en-IN')}</strong></div>
        ${i.extra_lesson_fee > 0 ? `<div class="inv-row"><span>Extra Lessons</span><strong>₹${i.extra_lesson_fee.toLocaleString('en-IN')}</strong></div>` : ''}
        ${i.licence_service_fee > 0 ? `<div class="inv-row"><span>Licence Assistance Service Fee</span><strong>₹${i.licence_service_fee.toLocaleString('en-IN')}</strong></div>` : ''}
        ${i.discount_amount > 0 ? `<div class="inv-row"><span>Discount</span><strong>-₹${i.discount_amount.toLocaleString('en-IN')}</strong></div>` : ''}
        <div class="inv-row"><span>Taxable School Fee Subtotal</span><strong>₹${i.taxable_amount.toLocaleString('en-IN')}</strong></div>
        <div class="inv-row"><span>GST (${i.gst_applicable ? i.gst_rate + '%' : 'Disabled'})</span><strong>₹${i.gst_amount.toLocaleString('en-IN')}</strong></div>
        <div class="inv-row" style="background:#fffbeb;padding:7px 8px;border-radius:6px;"><span>Government RTO Fee (Pass-through, No GST)</span><strong>₹${i.govt_fee_amount.toLocaleString('en-IN')}</strong></div>
        <div class="inv-row total"><span>Grand Total</span><span>₹${i.total_amount.toLocaleString('en-IN')}</span></div>
        <div class="inv-row"><span>Paid to Date</span><strong style="color:#059669;">₹${i.paid_amount.toLocaleString('en-IN')}</strong></div>
        <div class="inv-row"><span>Balance Due</span><strong style="color:${i.balance_due > 0 ? '#b45309' : '#059669'};">₹${i.balance_due.toLocaleString('en-IN')}</strong></div>
        <div style="margin-top:16px;text-align:right;" class="no-print"><button class="btn btn-primary" onclick="window.print()">Print / Save PDF</button></div>
      </div>
    `, null, 'Close', true);
  },

  openPayoutCalcModal() {
    const start = new Date(); start.setDate(1);
    openModal('Calculate Instructor Payouts (Hours Taught)', `
      <form id="po-form"><div class="form-grid">
        <div class="form-group"><label>Period Start</label><input class="form-control" type="date" name="period_start" value="${start.toISOString().slice(0,10)}" required/></div>
        <div class="form-group"><label>Period End</label><input class="form-control" type="date" name="period_end" value="${todayStr()}" required/></div>
      </div></form>
    `, async () => {
      const d = formToObj('po-form'); d.save = true;
      const res = await api('/finance/payouts/calculate', { method: 'POST', body: d });
      toast(`Calculated payouts for ${res.payouts.length} instructors!`);
      closeModal(); FG_PAGES.renderFinance(document.getElementById('page-content'), 'payouts');
    }, 'Generate Payouts');
  },

  async markPayoutPaid(id) {
    await api(`/finance/payouts/${id}/mark-paid`, { method: 'PATCH' });
    toast('Instructor payout marked paid.');
    FG_PAGES.renderFinance(document.getElementById('page-content'), 'payouts');
  },

  openExpenseModal() {
    openModal('Log Operational Expense', `
      <form id="exp-form"><div class="form-grid">
        <div class="form-group"><label>Category</label><select class="form-control" name="category"><option value="insurance">Insurance</option><option value="rent">Office Rent</option><option value="utilities">Utilities</option><option value="salary">Staff Salary</option><option value="marketing">Marketing</option><option value="equipment">Equipment</option><option value="other">Other</option></select></div>
        <div class="form-group"><label>Date</label><input class="form-control" type="date" name="expense_date" value="${todayStr()}" required/></div>
        <div class="form-group"><label>Amount (₹)</label><input class="form-control" type="number" step="0.01" name="amount" required/></div>
        <div class="form-group"><label>Payment Method</label><select class="form-control" name="payment_method"><option value="upi">UPI</option><option value="bank">Bank Transfer</option><option value="card">Card</option><option value="cash">Cash</option></select></div>
        <div class="form-group full"><label>Description</label><input class="form-control" name="description" placeholder="e.g. Monthly office electricity bill" required/></div>
        <div class="form-group full"><label>Vendor</label><input class="form-control" name="vendor" placeholder="Optional"/></div>
      </div></form>
    `, async () => {
      const d = formToObj('exp-form'); d.amount = Number(d.amount);
      await api('/finance/expenses', { method: 'POST', body: d });
      toast('Expense recorded!'); closeModal(); FG_PAGES.renderFinance(document.getElementById('page-content'), 'expenses');
    }, 'Save Expense');
  },

  async deleteExpense(id) {
    confirmDialog('Delete Expense?', 'This will permanently remove the expense record.', async () => {
      await api(`/finance/expenses/${id}`, { method: 'DELETE' });
      toast('Expense deleted.'); FG_PAGES.renderFinance(document.getElementById('page-content'), 'expenses');
    }, true);
  },

  openRefundModal(paymentId, maxAmt) {
    openModal('Issue Payment Refund', `
      <form id="ref-form"><div class="form-grid">
        <div class="form-group"><label>Refund Amount (max ₹${maxAmt})</label><input class="form-control" type="number" step="0.01" name="amount" value="${maxAmt}" max="${maxAmt}" required/></div>
        <div class="form-group"><label>Reason</label><input class="form-control" name="reason" value="Learner course withdrawal" required/></div>
      </div></form>
    `, async () => {
      const d = formToObj('ref-form'); d.amount = Number(d.amount);
      await api(`/finance/payments/${paymentId}/refund`, { method: 'POST', body: d });
      toast('Refund recorded & invoice balance updated.'); closeModal(); FG_PAGES.renderFinance(document.getElementById('page-content'), 'payments');
    }, 'Issue Refund');
  },

  // ---------------- System Settings (Admin) ----------------
  async renderSettings(container) {
    const items = await api('/settings');
    container.innerHTML = `
      <div class="page-head">
        <div><h2>System Settings</h2><p>Configure GST, extra lesson fees, cancellation rules, RTO timelines &amp; operating hours.</p></div>
        <button class="btn btn-emerald" id="save-settings-btn">Save All Settings</button>
      </div>
      <div class="card"><div class="card-body"><form id="settings-form"><div class="form-grid">
        ${items.map(s => `
          <div class="form-group">
            <label>${esc(s.label)}</label>
            <input class="form-control" name="${esc(s.key)}" value="${esc(s.value)}"/>
            <span style="font-size:11px;color:#64748b;">${esc(s.description || '')}</span>
          </div>`).join('')}
      </div></form></div></div>
    `;
    document.getElementById('save-settings-btn').onclick = async () => {
      const obj = formToObj('settings-form');
      const payload = Object.entries(obj).map(([key, value]) => ({ key, value }));
      await api('/settings', { method: 'PUT', body: payload });
      toast('Settings saved successfully!');
    };
  },

  // ---------------- Security Audit Logs & User Control (Admin Only) ----------------
  async renderAuditLogs(container) {
    const [logs, users] = await Promise.all([
      api('/audit-logs?limit=100'),
      api('/users'),
    ]);
    container.innerHTML = `
      <div class="page-head">
        <div><h2>Audit &amp; Security Logs</h2><p>Administrator-only trail of authentication events, account changes, and document access. Passwords &amp; tokens are never logged.</p></div>
      </div>
      <div class="card">
        <div class="card-header">
          <h3>User Accounts (${users.length})</h3>
          <button class="btn btn-primary btn-sm" onclick="FG_PAGES.openCreateAccountModal()">+ Create Account</button>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>${users.map(u => `
            <tr>
              <td><strong>${esc(u.full_name)}</strong></td>
              <td>${esc(u.email)}</td>
              <td><span class="badge badge-navy">${esc(u.role)}</span></td>
              <td><span class="badge ${u.is_active ? 'badge-green' : 'badge-red'}">${u.is_active ? 'Active' : 'Deactivated'}</span></td>
              <td>${u.id !== state.user.id ? `<button class="btn ${u.is_active ? 'btn-danger' : 'btn-emerald'} btn-sm" onclick="FG_PAGES.toggleUserActive(${u.id})">${u.is_active ? 'Deactivate' : 'Activate'}</button>` : '<span style="font-size:11.5px;color:#94a3b8;">Current Admin</span>'}</td>
            </tr>`).join('')}</tbody>
        </table></div>
      </div>
      <div class="card">
        <div class="card-header"><h3>Recent Security Events (${logs.length})</h3></div>
        <div class="table-wrap"><table>
          <thead><tr><th>Time</th><th>Action</th><th>User</th><th>Resource</th><th>IP</th><th>Details</th></tr></thead>
          <tbody>${logs.length ? logs.map(l => `
            <tr>
              <td style="white-space:nowrap;font-size:12px;">${esc((l.created_at || '').replace('T', ' ').slice(0, 19))}</td>
              <td><span class="badge ${l.action.includes('fail') || l.action.includes('block') ? 'badge-red' : l.action.includes('login_success') || l.action.includes('register') ? 'badge-green' : 'badge-navy'}">${esc(l.action)}</span></td>
              <td>${esc(l.user_email || '—')}</td>
              <td>${esc(l.resource || '—')}</td>
              <td>${esc(l.ip_address || '—')}</td>
              <td style="font-size:12px;color:#64748b;">${esc(l.details || '—')}</td>
            </tr>`).join('') : '<tr><td colspan="6"><div class="empty-state">No audit events recorded yet.</div></td></tr>'}</tbody>
        </table></div>
      </div>
    `;
  },

  async toggleUserActive(userId) {
    await api(`/users/${userId}/toggle-active`, { method: 'PATCH' });
    toast('User account status updated.');
    FG_PAGES.renderAuditLogs(document.getElementById('page-content'));
  },

  async openCreateAccountModal() {
    const learnersResp = await api('/learners?page_size=200');
    const learners = learnersResp.items || [];
    let checkAdmPw = () => ({ allValid: false });

    const body = `
      <form id="adm-create-acct-form" novalidate autocomplete="off">
        <div class="form-grid">
          <div class="form-group full">
            <label for="ac-role">Account Type</label>
            <select class="form-control" id="ac-role" name="role_type">
              <option value="learner">Student / Learner</option>
              <option value="staff">Office Staff</option>
              <option value="instructor">Instructor</option>
              <option value="parent">Parent / Guardian (Linked to Student)</option>
              <option value="admin">Administrator</option>
            </select>
          </div>
          <div class="form-group full"><label for="ac-name">Full Name</label><input class="form-control" id="ac-name" name="full_name" required /></div>
          <div class="form-group"><label for="ac-email">Email Address</label><input class="form-control" id="ac-email" type="email" name="email" autocomplete="off" required /></div>
          <div class="form-group"><label for="ac-phone">Phone Number</label><input class="form-control" id="ac-phone" type="tel" name="phone" placeholder="9876543210" required /></div>
          ${FG_PASSWORD.fieldHtml('ac-pw', 'password', 'Password', 'Create strong password')}
          ${FG_PASSWORD.fieldHtml('ac-pw2', 'confirm_password', 'Confirm Password', 'Repeat password')}
          <div class="form-group full">${FG_PASSWORD.checklistHtml('ac')}</div>
        </div>
        <div id="ac-extra-inst" class="form-grid" style="display:none;margin-top:8px;">
          <div class="form-group"><label>Gender</label><select class="form-control" name="gender"><option value="male">Male</option><option value="female">Female</option></select></div>
          <div class="form-group"><label>Shift</label><select class="form-control" name="shift_type"><option value="both">Both (6 AM–8 PM)</option><option value="morning">Morning (6 AM–2 PM)</option><option value="evening">Evening (12 PM–8 PM)</option></select></div>
          <div class="form-group"><label>Specialization</label><select class="form-control" name="specialization"><option value="both">Car &amp; Scooter</option><option value="car">Car Only</option><option value="scooter">Scooter Only</option></select></div>
          <div class="form-group"><label>Hourly Rate (₹)</label><input class="form-control" type="number" name="hourly_rate" value="320" min="100" /></div>
        </div>
        <div id="ac-extra-parent" class="form-grid" style="display:none;margin-top:8px;">
          <div class="form-group full"><label>Link to Student</label><select class="form-control" name="learner_id">${learners.map(l => `<option value="${l.id}">${esc(l.full_name)} (${esc(l.learner_code)})</option>`).join('')}</select></div>
          <div class="form-group"><label>Relationship</label><select class="form-control" name="relationship_type"><option value="father">Father</option><option value="mother">Mother</option><option value="guardian">Guardian</option></select></div>
          <div class="form-group"><label style="margin-top:22px;" class="checkbox-row"><input type="checkbox" name="consent_granted" value="1" /><span>Learner consent granted</span></label></div>
        </div>
      </form>
    `;

    openModal('Create New User Account', body, async () => {
      const form = document.getElementById('adm-create-acct-form');
      const d = formToObj('adm-create-acct-form');
      if (!String(d.full_name || '').trim() || String(d.full_name).trim().length < 2) {
        toast('Enter a valid full name.', 'error'); return false;
      }
      const cleanedPhone = String(d.phone || '').replace(/[\s\-()]/g, '');
      if (!/^(?:\+?91|0)?[6-9]\d{9}$/.test(cleanedPhone)) {
        toast('Enter a valid 10-digit Indian mobile number.', 'error'); return false;
      }
      if (!checkAdmPw().allValid) {
        toast('Password must satisfy every checklist requirement and match confirmation.', 'error'); return false;
      }
      const roleType = d.role_type;
      if (roleType === 'admin' || roleType === 'staff') {
        await api('/users', {
          method: 'POST',
          body: { full_name: d.full_name, email: d.email, phone: cleanedPhone.slice(-10), password: d.password, role_name: roleType },
        });
      } else if (roleType === 'instructor') {
        await api('/instructors', {
          method: 'POST',
          body: {
            full_name: d.full_name, email: d.email, phone: cleanedPhone.slice(-10), password: d.password,
            gender: d.gender, shift_type: d.shift_type, specialization: d.specialization, hourly_rate: Number(d.hourly_rate || 320),
          },
        });
      } else if (roleType === 'parent') {
        if (!d.learner_id) { toast('Please select a student to link.', 'error'); return false; }
        const consentEl = form.querySelector('[name="consent_granted"]');
        await api(`/learners/${Number(d.learner_id)}/parents`, {
          method: 'POST',
          body: {
            full_name: d.full_name, email: d.email, phone: cleanedPhone.slice(-10), password: d.password,
            relationship_type: d.relationship_type || 'guardian', consent_granted: !!(consentEl && consentEl.checked),
          },
        });
      } else {
        await api('/learners', {
          method: 'POST',
          body: {
            full_name: d.full_name, email: d.email, phone: cleanedPhone.slice(-10),
            create_portal_login: true, portal_password: d.password,
          },
        });
      }
      toast(`${roleType.charAt(0).toUpperCase() + roleType.slice(1)} account created successfully.`);
      FG_PAGES.renderAuditLogs(document.getElementById('page-content'));
    }, 'Create Account');

    const modalRoot = document.getElementById('modal-root');
    FG_PASSWORD.bindToggles(modalRoot);
    checkAdmPw = FG_PASSWORD.bindLive({ prefix: 'ac', pwId: 'ac-pw', confirmId: 'ac-pw2', emailId: 'ac-email', nameId: 'ac-name' });
    const roleSel = document.getElementById('ac-role');
    const syncExtra = () => {
      document.getElementById('ac-extra-inst').style.display = roleSel.value === 'instructor' ? '' : 'none';
      document.getElementById('ac-extra-parent').style.display = roleSel.value === 'parent' ? '' : 'none';
    };
    roleSel.onchange = syncExtra;
    syncExtra();
  },
};
