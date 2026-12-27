// FirstGear Driving School — Public Landing & Secure Authentication Portal
// SECURITY: Zero demo logins, zero hardcoded credentials, zero role-switching controls.
window.FG_LANDING = {
  heroCtrl: null,
  viewerCtrl: null,

  cleanup() {
    if (this.heroCtrl) { this.heroCtrl.destroy(); this.heroCtrl = null; }
    if (this.viewerCtrl) { this.viewerCtrl.destroy(); this.viewerCtrl = null; }
  },

  async render(mode = 'login', scrollToAuth = false) {
    this.cleanup();
    const app = document.getElementById('app');

    // Public course catalog (non-PII)
    let courses = state.courses || [];
    if (!courses.length) {
      try {
        const r = await fetch('/api/v1/courses');
        if (r.ok) { courses = await r.json(); state.courses = courses; }
      } catch {}
    }

    const modules = [
      ['users', 'Student Management', 'Streamlined enquiry conversion, private document vault, digital enrollment forms & full training history.', false],
      ['award', 'Instructor Management', 'Morning & evening shifts, women-instructor requests, leave cover & hours-based payout tracking.', true],
      ['car', 'Vehicle Management', '12 dual-control cars & 6 scooters with expiry reminders, fuel logs, breakdown reassignment & fine tracing.', false],
      ['calendar', 'Lesson Scheduling', '15-minute slot booking with triple conflict prevention (instructor, vehicle & learner) and cancellation policies.', false],
      ['check', 'Attendance Tracking', 'Automatic lesson-status attendance for completed, late-cancelled & upcoming classes linked to balances.', true],
      ['wallet', 'Payment Tracking', 'Partial Cash/Card/UPI payments, refunds, operational expenses, GST invoices & pass-through RTO fees.', false],
      ['trend', 'Driving Progress', '6-skill evaluations (steering, clutch, reverse parking, hill starts) shared securely with authorized viewers.', true],
      ['dashboard', 'Reports & Analytics', 'Real-time revenue, net operating margin, 1st-attempt RTO pass rate, CSV export & print-ready reports.', false],
    ];

    app.innerHTML = `
      <div class="landing-root">
        <!-- Sticky Light Glass Navbar -->
        <header class="landing-nav">
          <a href="#hero-top" class="brand-mark">
            <div class="brand-logo">${FG_ICONS.steering}</div>
            <span>FirstGear</span>
          </a>
          <nav class="landing-nav-links">
            <a href="#fleet-3d">Fleet 3D</a>
            <a href="#platform-modules">Platform</a>
            <a href="#courses-section">Courses</a>
            <a href="#auth-section">Sign In</a>
          </nav>
          <div class="landing-nav-cta">
            <button class="btn btn-outline btn-sm" onclick="FG_LANDING.focusAuth('login')">Sign In</button>
            <button class="btn btn-primary btn-sm" onclick="FG_LANDING.focusAuth('register')">Register</button>
          </div>
        </header>

        <!-- Hero Section with Live 3D Winding Road & Moving Sedan -->
        <section class="hero-3d" id="hero-top">
          <canvas id="hero-road-canvas" class="hero-canvas"></canvas>
          <div class="hero-overlay">
            <div>
              <div class="hero-badge"><span class="dot"></span> Next-Gen Driving School SaaS · Pune MH-12</div>
              <h1 class="hero-title">Your Journey to <span>Confident Driving</span> Starts Here.</h1>
              <p class="hero-sub">Smarter driving lessons. Expert instructors. Better driving experiences. Everything managed in one secure place — from first enquiry to permanent licence.</p>
              <div class="hero-actions">
                <a href="#courses-section" class="btn btn-primary">Explore Our Courses</a>
                <button class="btn btn-outline" onclick="FG_LANDING.focusAuth('login')">Sign In to Portal</button>
              </div>
              <div class="hero-stats-float">
                <div class="glass-stat"><strong data-count="120" data-suffix="+">120+</strong><span>New Learners / mo</span></div>
                <div class="glass-stat"><strong data-count="18" data-suffix="">18</strong><span>Training Fleet Vehicles</span></div>
                <div class="glass-stat"><strong data-count="10" data-suffix="">10</strong><span>Certified Instructors</span></div>
              </div>
            </div>
            <div></div>
          </div>
        </section>

        <!-- Smooth Scroll Winding Road Transition -->
        <div class="road-transition" aria-hidden="true">
          <svg viewBox="0 0 1440 84" preserveAspectRatio="none">
            <path d="M0,48 C280,10 560,82 880,38 C1140,4 1320,62 1440,36 L1440,84 L0,84 Z" fill="#ffffff"/>
            <path d="M0,48 C280,10 560,82 880,38 C1140,4 1320,62 1440,36" fill="none" stroke="#dbeafe" stroke-width="4"/>
            <path d="M0,48 C280,10 560,82 880,38 C1140,4 1320,62 1440,36" fill="none" stroke="#2563eb" stroke-width="2" stroke-dasharray="10 10" opacity="0.45"/>
          </svg>
        </div>

        <!-- Interactive 3D Vehicle Studio -->
        <section class="section-wrap reveal" id="fleet-3d">
          <span class="section-kicker">Interactive 3D Showroom</span>
          <h2 class="section-title">Inspect our dual-control training fleet.</h2>
          <p class="section-sub">Drag to orbit 360° around FirstGear's luxury-spec training sedan or urban scooter. Toggle finishes, LED safety lighting, and dual-control specs.</p>
          <div class="studio-card">
            <div class="studio-canvas-wrap">
              <canvas id="studio-car-canvas"></canvas>
              <div class="studio-hint">Drag to rotate 360°</div>
            </div>
            <div class="studio-panel">
              <div>
                <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.08em;color:#64748b;margin-bottom:8px;">Vehicle Type</div>
                <div class="btn-group">
                  <button class="toggle-chip active" id="st-type-sedan">Dual-Control Sedan</button>
                  <button class="toggle-chip" id="st-type-scooter">City Scooter</button>
                </div>
              </div>
              <div>
                <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.08em;color:#64748b;margin-bottom:8px;">Exterior Finish</div>
                <div class="swatch-row">
                  <button class="swatch active" style="background:#2563eb;" title="Electric Blue" data-col="#2563eb"></button>
                  <button class="swatch" style="background:#0b1b3b;" title="Midnight Navy" data-col="#0b1b3b"></button>
                  <button class="swatch" style="background:#cbd5e1;" title="Glacier Silver" data-col="#94a3b8"></button>
                  <button class="swatch" style="background:#10b981;" title="Mint Mist" data-col="#10b981"></button>
                </div>
              </div>
              <div>
                <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.08em;color:#64748b;margin-bottom:8px;">Interactive Systems</div>
                <div class="btn-group">
                  <button class="toggle-chip active" id="st-lights">LED Lights On</button>
                  <button class="toggle-chip active" id="st-hotspots">Safety Callouts</button>
                </div>
              </div>
              <div style="padding-top:12px;border-top:1px solid #e2ebf5;display:grid;grid-template-columns:1fr 1fr;gap:12px;">
                <div><strong style="font-size:18px;color:#0b1b3b;">12 Cars</strong><div style="font-size:11.5px;color:#64748b;">Dual brake &amp; clutch</div></div>
                <div><strong style="font-size:18px;color:#059669;">6 Scooters</strong><div style="font-size:11.5px;color:#64748b;">Automatic learner ready</div></div>
              </div>
            </div>
          </div>
        </section>

        <!-- 8-Module Platform Bento Showcase -->
        <section class="section-wrap reveal" id="platform-modules" style="padding-top:24px;">
          <span class="section-kicker">Complete Operating System</span>
          <h2 class="section-title">Everything your driving school needs, connected.</h2>
          <p class="section-sub">Private workspaces protected by strong authentication and strict role-based authorization on the backend.</p>
          <div class="bento-grid">
            ${modules.map(([icon, title, desc, mint]) => `
              <div class="bento-card">
                <div class="bento-icon ${mint ? 'mint' : ''}">${FG_ICONS[icon]}</div>
                <h3>${title}</h3>
                <p>${desc}</p>
              </div>
            `).join('')}
          </div>
        </section>

        <!-- Live Courses Showcase (Public Catalog, Zero PII) -->
        ${courses.length ? `
        <section class="section-wrap reveal" id="courses-section" style="padding-top:24px;">
          <span class="section-kicker">Transparent Pricing</span>
          <h2 class="section-title">Structured courses for every driver.</h2>
          <p class="section-sub">GST configurable and government RTO fees itemized separately on every invoice.</p>
          <div class="grid-4">
            ${courses.map(c => `
              <div class="bento-card" style="display:flex;flex-direction:column;justify-content:space-between;border-top:3px solid ${c.code === 'CAR_LICENCE' ? '#10b981' : '#2563eb'};">
                <div>
                  <span class="badge ${c.vehicle_type === 'car' ? 'badge-navy' : 'badge-green'}">${esc(c.vehicle_type)}</span>
                  <h3 style="font-size:18px;margin-top:12px;">${esc(c.name)}</h3>
                  <div style="font-size:28px;font-weight:800;color:#2563eb;margin:6px 0 10px;letter-spacing:-0.025em;">₹${Math.round(c.fee).toLocaleString('en-IN')}${c.is_per_lesson ? '<span style="font-size:12px;color:#64748b;font-weight:500;"> / lesson</span>' : ''}</div>
                  <p style="margin-bottom:14px;">${esc(c.description || '')}</p>
                  <div style="font-size:12.5px;color:#334155;display:flex;flex-direction:column;gap:4px;margin-bottom:18px;">
                    <div>✓ <strong>${c.total_lessons}</strong> lessons × <strong>${c.lesson_duration_minutes} min</strong></div>
                    ${c.includes_pickup ? '<div>✓ Home pick-up included</div>' : ''}
                    ${c.simulator_sessions_included ? `<div>✓ ${c.simulator_sessions_included} simulator sessions</div>` : ''}
                    ${c.includes_licence_assistance ? '<div>✓ RTO booking &amp; school test car</div>' : ''}
                  </div>
                </div>
                <button class="btn btn-outline btn-sm" style="width:100%;" onclick="FG_LANDING.focusAuth('register')">Enroll Now</button>
              </div>
            `).join('')}
          </div>
        </section>` : ''}

        <!-- Clean Secure Sign In / Learner Registration Section -->
        <section class="section-wrap reveal" id="auth-section" style="padding-top:24px;">
          <div class="auth-section-wrap">
            <div>
              <span class="section-kicker">Protected Portal</span>
              <h2 class="section-title" style="margin-bottom:12px;">Welcome back to FirstGear.</h2>
              <p class="section-sub" style="margin-bottom:20px;">Sign in with your registered email and password to access your private workspace. All accounts, records, and documents are protected by authenticated backend authorization.</p>
              <div class="auth-trust-list">
                <div class="auth-trust-item"><span class="auth-trust-icon">${FG_ICONS.shield}</span><span>Encrypted sessions with server-side logout revocation</span></div>
                <div class="auth-trust-item"><span class="auth-trust-icon">${FG_ICONS.check}</span><span>Strict learner, parent &amp; staff data isolation</span></div>
                <div class="auth-trust-item"><span class="auth-trust-icon">${FG_ICONS.award}</span><span>Public self-registration is limited to new learners</span></div>
              </div>
            </div>

            <div class="auth-card" id="landing-auth-card">
              ${this.authFormHtml(mode)}
            </div>
          </div>
        </section>

        <footer class="landing-footer">
          <strong>FirstGear Driving School</strong> · FC Road, Shivajinagar, Pune, Maharashtra · MH-12 RTO Ready
          <div style="margin-top:8px;display:flex;justify-content:center;gap:18px;font-size:12px;">
            <a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.openPrivacyModal()">Privacy Policy</a>
            <a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.openTermsModal()">Terms of Service</a>
          </div>
        </footer>
      </div>
    `;

    // Bind live 3D scenes
    this.heroCtrl = FG_3D.mountHeroRoad(document.getElementById('hero-road-canvas'));
    this.viewerCtrl = FG_3D.mountCarViewer(document.getElementById('studio-car-canvas'), {
      color: '#2563eb', lights: true, hotspots: true, type: 'sedan',
    });

    // Studio interactive controls
    const setActiveChip = (id, on) => { const el = document.getElementById(id); if (el) el.classList.toggle('active', on); };
    const bSed = document.getElementById('st-type-sedan');
    const bSco = document.getElementById('st-type-scooter');
    if (bSed && bSco) {
      bSed.onclick = () => { this.viewerCtrl.setType('sedan'); setActiveChip('st-type-sedan', true); setActiveChip('st-type-scooter', false); };
      bSco.onclick = () => { this.viewerCtrl.setType('scooter'); setActiveChip('st-type-scooter', true); setActiveChip('st-type-sedan', false); };
    }
    let lightsOn = true, hotOn = true;
    const bL = document.getElementById('st-lights');
    if (bL) bL.onclick = () => { lightsOn = !lightsOn; this.viewerCtrl.setLights(lightsOn); setActiveChip('st-lights', lightsOn); bL.textContent = lightsOn ? 'LED Lights On' : 'LED Lights Off'; };
    const bH = document.getElementById('st-hotspots');
    if (bH) bH.onclick = () => { hotOn = !hotOn; this.viewerCtrl.setHotspots(hotOn); setActiveChip('st-hotspots', hotOn); };
    document.querySelectorAll('.swatch').forEach(sw => {
      sw.onclick = () => {
        document.querySelectorAll('.swatch').forEach(x => x.classList.remove('active'));
        sw.classList.add('active');
        this.viewerCtrl.setColor(sw.dataset.col);
      };
    });

    // Animated scroll-reveal
    const obs = new IntersectionObserver((entries) => {
      entries.forEach(en => {
        if (en.isIntersecting) { en.target.classList.add('in'); obs.unobserve(en.target); }
      });
    }, { threshold: 0.12 });
    document.querySelectorAll('.reveal').forEach(el => obs.observe(el));

    // Hero count-up stats
    document.querySelectorAll('.glass-stat strong[data-count]').forEach(el => {
      const target = Number(el.dataset.count);
      const suffix = el.dataset.suffix || '';
      let cur = 0;
      const step = Math.max(1, Math.ceil(target / 28));
      const iv = setInterval(() => {
        cur += step;
        if (cur >= target) { el.textContent = target + suffix; clearInterval(iv); }
        else { el.textContent = cur + suffix; }
      }, 24);
    });

    this.bindAuthForms();
    if (scrollToAuth) {
      const sec = document.getElementById('auth-section');
      if (sec) sec.scrollIntoView({ behavior: 'smooth' });
    }
  },

  authFormHtml(mode, regRole = 'learner') {
    if (mode === 'forgot') {
      return `
        <h2>Reset password</h2>
        <p class="sub">Enter your registered email to request a password reset link, or enter a reset token below.</p>
        <form id="forgot-form" autocomplete="off">
          <div class="form-group">
            <label for="forgot-email">Email Address</label>
            <input class="form-control" type="email" name="email" id="forgot-email" autocomplete="off" placeholder="you@example.com" required />
          </div>
          <button class="btn btn-primary" type="submit" style="width:100%;padding:11px;margin-top:6px;">Request Reset Link</button>
        </form>
        <p style="text-align:center;font-size:12.5px;color:#64748b;margin-top:14px;">
          <a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.switchAuthMode('reset')">Have a reset token?</a> ·
          <a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.switchAuthMode('login')">Back to Sign In</a>
        </p>
      `;
    }
    if (mode === 'reset') {
      return `
        <h2>Set a new password</h2>
        <p class="sub">Enter your single-use reset token and choose a strong password.</p>
        <form id="reset-form" novalidate autocomplete="off">
          <div class="form-group"><label for="rst-token">Reset Token</label><input class="form-control" id="rst-token" name="token" placeholder="Paste your reset token" required /></div>
          <div class="form-grid">
            ${FG_PASSWORD.fieldHtml('rst-pw', 'new_password', 'New Password', 'Strong password')}
            ${FG_PASSWORD.fieldHtml('rst-pw2', 'confirm_new_password', 'Confirm Password', 'Re-enter password')}
          </div>
          ${FG_PASSWORD.checklistHtml('rst')}
          <button class="btn btn-primary" type="submit" style="width:100%;padding:11px;margin-top:6px;">Reset Password</button>
        </form>
        <p style="text-align:center;font-size:12.5px;color:#64748b;margin-top:14px;"><a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.switchAuthMode('login')">Back to Sign In</a></p>
      `;
    }
    if (mode === 'register') {
      const roles = [
        ['learner', 'Student'],
        ['parent', 'Parent'],
        ['instructor', 'Instructor'],
        ['staff', 'Staff'],
        ['admin', 'Admin'],
      ];
      const tabsHtml = `
        <div class="reg-role-tabs" role="tablist" aria-label="Account type">
          ${roles.map(([k, lbl]) => `<button type="button" role="tab" aria-selected="${regRole === k}" class="reg-role-tab ${regRole === k ? 'active' : ''}" onclick="FG_LANDING.switchAuthMode('register', '${k}')">${lbl}</button>`).join('')}
        </div>
      `;
      if (regRole !== 'learner') {
        const meta = {
          parent: {
            title: 'Parent / Guardian Account',
            desc: 'Parent accounts are linked directly to an enrolled student with learner consent by the FirstGear office. Contact the front desk to link your email, then sign in here.',
          },
          instructor: {
            title: 'Instructor Account',
            desc: 'For security, instructor accounts are created only by an authorized FirstGear Administrator after verifying driving trainer credentials and shift assignment.',
          },
          staff: {
            title: 'Office Staff Account',
            desc: 'Office staff accounts handle enquiries, admissions, billing, and RTO paperwork. For security, they cannot self-register — ask your Administrator to create your account.',
          },
          admin: {
            title: 'Administrator Account',
            desc: 'Administrator accounts have full school access and can never be created through public signup. Please sign in with your authorized Admin credentials.',
          },
        }[regRole];
        return `
          <h2>Create account</h2>
          <p class="sub">Select your account type below.</p>
          ${tabsHtml}
          <div class="role-info-box">
            <span class="role-info-badge">Admin-Provisioned Only</span>
            <h3>${meta.title}</h3>
            <p>${meta.desc}</p>
            <button type="button" class="btn btn-primary" style="width:100%;max-width:260px;padding:10px;margin-top:4px;" onclick="FG_LANDING.switchAuthMode('login')">Go to Sign In</button>
          </div>
          <p style="text-align:center;font-size:12.5px;color:#64748b;margin-top:16px;">New driving student? <a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.switchAuthMode('register', 'learner')">Register as Student</a></p>
        `;
      }
      return `
        <h2>Create account</h2>
        <p class="sub">Self-registration is open for new students (learners).</p>
        ${tabsHtml}
        <form id="reg-form" novalidate autocomplete="off">
          <div class="form-grid">
            <div class="form-group full"><label for="reg-name">Full Name</label><input class="form-control" id="reg-name" name="full_name" autocomplete="name" required/></div>
            <div class="form-group"><label for="reg-email">Email Address</label><input class="form-control" id="reg-email" type="email" name="email" autocomplete="off" placeholder="you@example.com" required/></div>
            <div class="form-group"><label for="reg-phone">Phone Number</label><input class="form-control" id="reg-phone" type="tel" inputmode="tel" name="phone" autocomplete="tel" placeholder="9876543210" title="Enter a valid 10-digit Indian mobile number (starting with 6-9), optionally prefixed with +91" required/></div>
            ${FG_PASSWORD.fieldHtml('reg-pw', 'password', 'Password', 'Create strong password')}
            ${FG_PASSWORD.fieldHtml('reg-pw2', 'confirm_password', 'Confirm Password', 'Repeat password')}
            <div class="form-group full">${FG_PASSWORD.checklistHtml('reg')}</div>
            <div class="form-group full">
              <label class="checkbox-row">
                <input type="checkbox" id="reg-consent" name="consent_accepted" required/>
                <span>I agree to the <a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.openPrivacyModal()">Privacy Policy</a> and <a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.openTermsModal()">Terms of Service</a>.</span>
              </label>
            </div>
          </div>
          <button class="btn btn-primary" type="submit" style="width:100%;padding:11px;margin-top:6px;">Create Student Account</button>
        </form>
        <p style="text-align:center;font-size:12.5px;color:#64748b;margin-top:16px;">Already registered? <a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.switchAuthMode('login')">Sign in</a></p>
      `;
    }
    return `
      <h2>Sign in to FirstGear</h2>
      <p class="sub">Enter your registered credentials to continue.</p>
      <form id="login-form" autocomplete="off">
        <div class="form-group">
          <label for="login-email">Email Address</label>
          <input class="form-control" type="email" name="email" id="login-email" value="" autocomplete="off" readonly onfocus="this.removeAttribute('readonly');" placeholder="you@example.com" required />
        </div>
        <div class="form-group">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <label for="login-pass">Password</label>
            <a href="#" style="font-size:12px;color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.switchAuthMode('forgot')">Forgot password?</a>
          </div>
          <div style="position:relative;">
            <input class="form-control" type="password" name="password" id="login-pass" value="" autocomplete="new-password" readonly onfocus="this.removeAttribute('readonly');" placeholder="Enter your password" style="padding-right:64px;" required />
            <button type="button" id="toggle-pw-btn" aria-label="Show password" style="position:absolute;right:8px;top:50%;transform:translateY(-50%);border:none;background:transparent;color:#2563eb;font-size:12px;font-weight:600;cursor:pointer;padding:4px 6px;">Show</button>
          </div>
        </div>
        <button class="btn btn-primary" type="submit" style="width:100%;padding:11px;margin-top:8px;">Sign In</button>
      </form>
      <p style="text-align:center;font-size:12.5px;color:#64748b;margin-top:18px;">New learner? <a href="#" style="color:#2563eb;font-weight:600;" onclick="event.preventDefault();FG_LANDING.switchAuthMode('register')">Create learner account</a></p>
    `;
  },

  switchAuthMode(mode, regRole = 'learner') {
    const card = document.getElementById('landing-auth-card');
    if (card) {
      card.innerHTML = this.authFormHtml(mode, regRole);
      this.bindAuthForms();
    }
  },

  focusAuth(mode) {
    this.switchAuthMode(mode);
    const sec = document.getElementById('auth-section');
    if (sec) sec.scrollIntoView({ behavior: 'smooth' });
  },

  openPrivacyModal() {
    openModal('Privacy Policy', `
      <div style="font-size:13px;color:#334155;line-height:1.65;display:flex;flex-direction:column;gap:10px;">
        <p><strong>FirstGear Driving School</strong> collects only the information necessary to deliver driving instruction, lesson scheduling, licence assistance, and fee invoicing.</p>
        <p><strong>Data Isolation:</strong> Learner profiles, lesson progress, invoices, and uploaded documents are stored privately and restricted to authorized roles. Parents can only view linked learners when explicit consent is active.</p>
        <p><strong>Documents &amp; Credentials:</strong> Passwords are stored using salted bcrypt hashing. Uploaded ID and address proofs are never exposed publicly and downloads are audit-logged.</p>
        <p><strong>Retention &amp; Rights:</strong> Contact FirstGear administration to request correction, export, or removal of personal data subject to applicable legal/accounting retention requirements.</p>
      </div>
    `, null, 'Close');
  },

  openTermsModal() {
    openModal('Terms of Service', `
      <div style="font-size:13px;color:#334155;line-height:1.65;display:flex;flex-direction:column;gap:10px;">
        <p><strong>Accounts:</strong> You are responsible for keeping your credentials confidential and must notify school administration immediately of any unauthorized access.</p>
        <p><strong>Lesson Policy:</strong> Cancellations less than 3 hours prior to a scheduled lesson deduct 1 lesson from your active balance. Cancellations after a lesson starts are not permitted.</p>
        <p><strong>Acceptable Use:</strong> Public self-registration is strictly for learner accounts. Attempted unauthorized access to other users' records or administrative endpoints is logged and prohibited.</p>
        <p><strong>Fees &amp; Taxes:</strong> School fees, configurable GST, and pass-through government RTO charges are itemized separately on every invoice.</p>
      </div>
    `, null, 'Close');
  },

  bindAuthForms() {
    const pwToggle = document.getElementById('toggle-pw-btn');
    const pwInput = document.getElementById('login-pass');
    if (pwToggle && pwInput) {
      pwToggle.onclick = () => {
        const show = pwInput.type === 'password';
        pwInput.type = show ? 'text' : 'password';
        pwToggle.textContent = show ? 'Hide' : 'Show';
        pwToggle.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
      };
    }

    const lf = document.getElementById('login-form');
    if (lf) {
      const em = document.getElementById('login-email');
      const pw = document.getElementById('login-pass');
      if (em) em.value = '';
      if (pw) pw.value = '';
      lf.onsubmit = async (e) => {
        e.preventDefault();
        const d = formToObj('login-form');
        await doLogin(d.email, d.password);
      };
    }

    const ff = document.getElementById('forgot-form');
    if (ff) ff.onsubmit = async (e) => {
      e.preventDefault();
      const d = formToObj('forgot-form');
      const res = await api('/auth/forgot-password', { method: 'POST', body: { email: d.email } });
      toast(res.message);
      this.switchAuthMode('login');
    };

    FG_PASSWORD.bindToggles(document.getElementById('landing-auth-card') || document);

    const rsf = document.getElementById('reset-form');
    if (rsf) {
      const checkRst = FG_PASSWORD.bindLive({ prefix: 'rst', pwId: 'rst-pw', confirmId: 'rst-pw2' });
      rsf.onsubmit = async (e) => {
        e.preventDefault();
        const d = formToObj('reset-form');
        const st = checkRst();
        if (!st.allValid) { toast('Please satisfy all password requirements and confirm both match.', 'error'); return; }
        const res = await api('/auth/reset-password', { method: 'POST', body: d });
        toast(res.message);
        this.switchAuthMode('login');
      };
    }

    const rf = document.getElementById('reg-form');
    if (rf) {
      const checkReg = FG_PASSWORD.bindLive({ prefix: 'reg', pwId: 'reg-pw', confirmId: 'reg-pw2', emailId: 'reg-email', nameId: 'reg-name' });
      rf.onsubmit = async (e) => {
        e.preventDefault();
        const d = formToObj('reg-form');
        if (!String(d.full_name || '').trim() || String(d.full_name).trim().length < 2) {
          toast('Please enter your full name.', 'error');
          rf.querySelector('[name="full_name"]').focus();
          return;
        }
        const cleanedPhone = String(d.phone || '').replace(/[\s\-()]/g, '');
        if (!/^(?:\+?91|0)?[6-9]\d{9}$/.test(cleanedPhone)) {
          toast('Invalid phone number format. Enter a valid 10-digit Indian mobile number (e.g. 9876543210 or +91 9876543210).', 'error');
          rf.querySelector('[name="phone"]').focus();
          return;
        }
        const st = checkReg();
        if (!st.allValid) {
          toast('Please meet every password requirement (8–64 chars, upper, lower, digit, special, no spaces, no name/email, matching).', 'error');
          rf.querySelector('[name="password"]').focus();
          return;
        }
        const consentEl = rf.querySelector('[name="consent_accepted"]');
        if (!consentEl || !consentEl.checked) {
          toast('Please accept the Privacy Policy and Terms of Service.', 'error');
          return;
        }
        d.consent_accepted = true;
        const res = await api('/auth/register', { method: 'POST', body: d });
        state.token = res.access_token;
        state.user = res.user;
        localStorage.setItem('fg_token', state.token);
        toast('Account created! Welcome to FirstGear.');
        history.replaceState(null, '', '/dashboard');
        await bootShell();
      };
    }
  },
};
