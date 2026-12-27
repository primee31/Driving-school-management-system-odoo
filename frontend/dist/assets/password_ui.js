// Reusable Strong Password Policy, Real-Time Checklist, Strength Meter & Visibility Toggle
window.FG_PASSWORD = (function () {
  const COMMON = new Set([
    'password', 'password1', 'password123', 'password@1', 'password@123',
    'p@ssw0rd', 'p@ssword', 'p@ssword1', 'pass@123', 'pass@1234',
    '12345678', '123456789', '1234567890', 'qwerty123', 'qwerty@1',
    'qwerty@123', 'admin123', 'admin@123', 'admin@1234', 'welcome1',
    'welcome@1', 'welcome@123', 'letmein1', 'letmein@1', 'abc12345',
    'abc@1234', 'iloveyou', 'iloveyou@1', 'monkey123', 'dragon123',
    'master@1', 'trustno1', 'sunshine1', 'football1', 'princess1',
    'firstgear1', 'firstgear@1', 'firstgear@123', 'drive123', 'driving123',
    'india123', 'india@123', 'pune1234', 'pune@123', 'test1234',
    'test@123', 'user@123', 'staff123', 'staff@123', 'learner123',
    'learner@123', 'parent123', 'parent@123', 'instructor123',
    'changeme1', 'changeme@1', 'default@1', 'login@123', 'root@123',
  ]);

  function evaluate(pw, confirmPw, email, fullName) {
    const val = String(pw || '');
    const cval = String(confirmPw || '');
    const lower = val.toLowerCase();
    const emailClean = String(email || '').trim().toLowerCase();
    const localPart = emailClean.includes('@') ? emailClean.split('@')[0] : emailClean;
    const nameTokens = String(fullName || '').trim().toLowerCase().split(/[\s._-]+/).filter(t => t.length >= 3);

    const noPersonal =
      val.length === 0
        ? null
        : !((emailClean && lower.includes(emailClean)) || (localPart.length >= 3 && lower.includes(localPart)) || nameTokens.some(t => lower.includes(t)));
    const notCommon = val.length === 0 ? null : !COMMON.has(lower);

    const checks = {
      len: val.length === 0 ? null : (val.length >= 8 && val.length <= 64),
      upper: val.length === 0 ? null : /[A-Z]/.test(val),
      lower: val.length === 0 ? null : /[a-z]/.test(val),
      digit: val.length === 0 ? null : /\d/.test(val),
      special: val.length === 0 ? null : /[^A-Za-z0-9\s]/.test(val),
      nospace: val.length === 0 ? null : !/\s/.test(val),
      personal: noPersonal,
      common: notCommon,
      match: (val.length === 0 && cval.length === 0) ? null : (val.length > 0 && val === cval),
    };

    const scoreParts = ['len', 'upper', 'lower', 'digit', 'special', 'nospace', 'personal', 'common'].filter(k => checks[k] === true).length;
    let strength = { label: 'Enter password', pct: 0, cls: '' };
    if (val.length > 0) {
      if (scoreParts <= 4 || checks.common === false) {
        strength = { label: 'Weak', pct: 33, cls: 'weak' };
      } else if (scoreParts <= 7) {
        strength = { label: 'Medium', pct: 67, cls: 'medium' };
      } else {
        strength = { label: 'Strong', pct: 100, cls: 'strong' };
      }
    }

    const allValid = Object.values(checks).every(v => v === true);
    return { checks, strength, allValid };
  }

  function fieldHtml(id, name, label, placeholder = '', autocomplete = 'new-password') {
    return `
      <div class="form-group">
        <label for="${id}">${label}</label>
        <div class="pw-wrap">
          <input class="form-control pw-input" type="password" id="${id}" name="${name}" autocomplete="${autocomplete}" placeholder="${placeholder}" required />
          <button type="button" class="pw-toggle" data-target="${id}" aria-label="Show ${label}">Show</button>
        </div>
      </div>
    `;
  }

  function checklistHtml(prefix) {
    const items = [
      ['len', '8–64 chars'],
      ['upper', 'A–Z upper'],
      ['lower', 'a–z lower'],
      ['digit', '0–9 digit'],
      ['special', 'Special @#$!'],
      ['nospace', 'No spaces'],
      ['personal', 'No name/email'],
      ['common', 'Not common'],
      ['match', 'Match'],
    ];
    return `
      <div class="pw-meter-box" id="${prefix}-box">
        <div class="pw-strength-head">
          <span>Strength</span>
          <strong id="${prefix}-strength-label">Enter password</strong>
        </div>
        <div class="pw-strength-track"><div class="pw-strength-fill" id="${prefix}-strength-bar"></div></div>
        <ul class="pw-checklist">
          ${items.map(([k, lbl]) => `<li class="pw-rule pending" data-rule="${prefix}-${k}"><span class="pw-dot"></span><span>${lbl}</span></li>`).join('')}
        </ul>
      </div>
    `;
  }

  function bindToggles(root = document) {
    root.querySelectorAll('.pw-toggle').forEach(btn => {
      btn.onclick = () => {
        const inp = document.getElementById(btn.dataset.target);
        if (!inp) return;
        const show = inp.type === 'password';
        inp.type = show ? 'text' : 'password';
        btn.textContent = show ? 'Hide' : 'Show';
        btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
      };
    });
  }

  function bindLive({ prefix, pwId, confirmId, emailId, nameId, getEmail, getName }) {
    const pwEl = document.getElementById(pwId);
    const cfEl = document.getElementById(confirmId);
    const emEl = emailId ? document.getElementById(emailId) : null;
    const nmEl = nameId ? document.getElementById(nameId) : null;
    if (!pwEl) return () => ({ allValid: false });

    const update = () => {
      const em = getEmail ? getEmail() : (emEl ? emEl.value : '');
      const nm = getName ? getName() : (nmEl ? nmEl.value : '');
      const res = evaluate(pwEl.value, cfEl ? cfEl.value : '', em, nm);

      const bar = document.getElementById(`${prefix}-strength-bar`);
      const lbl = document.getElementById(`${prefix}-strength-label`);
      if (bar) {
        bar.style.width = `${res.strength.pct}%`;
        bar.className = `pw-strength-fill ${res.strength.cls}`;
      }
      if (lbl) {
        lbl.textContent = res.strength.label;
        lbl.className = res.strength.cls;
      }

      for (const [k, ok] of Object.entries(res.checks)) {
        const li = document.querySelector(`[data-rule="${prefix}-${k}"]`);
        if (!li) continue;
        li.className = `pw-rule ${ok === null ? 'pending' : ok ? 'ok' : 'bad'}`;
      }
      return res;
    };

    [pwEl, cfEl, emEl, nmEl].filter(Boolean).forEach(el => el.addEventListener('input', update));
    update();
    return update;
  }

  return { evaluate, fieldHtml, checklistHtml, bindToggles, bindLive };
})();
