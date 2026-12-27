// Crisp luxury-light SVG data visualization helpers (Electric Blue, Midnight Navy, Mint Green)
window.FG_CHARTS = {
  barTrend(data, labelKey, valueKey, color = '#2563eb') {
    if (!data || !data.length) return '<div class="empty-state">No revenue data yet.</div>';
    const maxVal = Math.max(...data.map(d => d[valueKey] || 0), 100);
    const w = 560, h = 216, padL = 52, padB = 30, padT = 22, padR = 14;
    const plotW = w - padL - padR, plotH = h - padT - padB;
    const step = plotW / data.length;
    const bw = Math.min(40, step * 0.58);

    const gridLines = [0, 0.25, 0.5, 0.75, 1].map(f => {
      const y = padT + plotH * (1 - f);
      const val = Math.round(maxVal * f);
      return `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="#e6eef8" stroke-dasharray="3,4"/>
              <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="#64748b">₹${val >= 1000 ? (val / 1000).toFixed(1) + 'k' : val}</text>`;
    }).join('');

    const bars = data.map((d, i) => {
      const val = d[valueKey] || 0;
      const bh = Math.max(3, (val / maxVal) * plotH);
      const x = padL + i * step + (step - bw) / 2;
      const y = padT + plotH - bh;
      return `<g>
        <title>${d[labelKey]}: ₹${val.toLocaleString('en-IN')}</title>
        <rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="8" fill="${val > 0 ? color : '#e2ebf6'}"/>
        <text x="${x + bw / 2}" y="${h - 10}" text-anchor="middle" font-size="11" fill="#475569">${d[labelKey]}</text>
        ${val > 0 ? `<text x="${x + bw / 2}" y="${y - 6}" text-anchor="middle" font-size="10" font-weight="600" fill="#0b1b3b">₹${val >= 1000 ? (val / 1000).toFixed(1) + 'k' : val}</text>` : ''}
      </g>`;
    }).join('');

    return `<svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block;">${gridLines}${bars}</svg>`;
  },

  horizontalBars(items, labelKey, valueKey, formatVal, barColor = '#2563eb') {
    if (!items || !items.length) return '<div class="empty-state">No data available.</div>';
    const maxVal = Math.max(...items.map(i => i[valueKey] || 0), 1);
    return items.map((item, idx) => {
      const val = item[valueKey] || 0;
      const pct = Math.max(2, Math.round((val / maxVal) * 100));
      const fill = idx === 0 ? '#10b981' : barColor;
      return `<div style="margin-bottom:13px;">
        <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:5px;">
          <span style="font-weight:600;color:#0b1b3b;">${item[labelKey]}</span>
          <span style="color:#475569;font-weight:600;">${formatVal(val)}</span>
        </div>
        <div class="progress-track" style="height:8px;">
          <div class="progress-fill" style="width:${pct}%;background:${fill};"></div>
        </div>
      </div>`;
    }).join('');
  },

  donut(items) {
    const total = items.reduce((s, i) => s + (i.amount || 0), 0);
    if (total <= 0) return '<div class="empty-state">No payments recorded yet.</div>';
    const colors = ['#2563eb', '#10b981', '#0b1b3b', '#94a3b8'];
    const r = 64, cx = 86, cy = 86, circ = 2 * Math.PI * r;
    let offset = 0;
    const arcs = items.map((item, idx) => {
      const frac = (item.amount || 0) / total;
      const dash = frac * circ;
      const seg = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${colors[idx % colors.length]}" stroke-width="22" stroke-dasharray="${dash} ${circ}" stroke-dashoffset="-${offset}" transform="rotate(-90 ${cx} ${cy})"/>`;
      offset += dash;
      return seg;
    }).join('');

    const rawPcts = items.map(item => ((item.amount || 0) / total) * 100);
    const floord = rawPcts.map(p => Math.floor(p));
    let rem = 100 - floord.reduce((a, b) => a + b, 0);
    rawPcts.map((p, idx) => ({ idx, frac: p - floord[idx] }))
      .sort((a, b) => b.frac - a.frac)
      .slice(0, Math.max(0, rem))
      .forEach(x => { floord[x.idx] += 1; });
    const legend = items.map((item, idx) => `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:14px;font-size:12.5px;margin-bottom:9px;">
        <span style="display:flex;align-items:center;gap:8px;">
          <i style="width:10px;height:10px;border-radius:3px;background:${colors[idx % colors.length]};display:inline-block;"></i>
          <strong style="color:#0b1b3b;">${item.method}</strong>
        </span>
        <span style="color:#475569;">₹${Math.round(item.amount).toLocaleString('en-IN')} (${floord[idx]}%)</span>
      </div>`).join('');
    return `<div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-around;gap:18px;">
      <svg width="172" height="172" viewBox="0 0 172 172">${arcs}
        <text x="${cx}" y="${cy - 4}" text-anchor="middle" font-size="11" fill="#64748b">Total</text>
        <text x="${cx}" y="${cy + 14}" text-anchor="middle" font-size="14" font-weight="750" fill="#0b1b3b">₹${Math.round(total / 1000)}k</text>
      </svg>
      <div style="flex:1;min-width:150px;">${legend}</div>
    </div>`;
  },

  skillBars(skills) {
    const labels = [
      ['steering', 'Steering Control'],
      ['braking', 'Braking & Clutch'],
      ['parking', 'Parking'],
      ['reversing', 'Reverse Parking'],
      ['hill_starts', 'Hill Starts'],
      ['road_awareness', 'Road Awareness'],
    ];
    return labels.map(([k, lbl]) => {
      const val = skills[k] || 0;
      const pct = Math.round((val / 5) * 100);
      const cls = val >= 4 ? '' : (val >= 3 ? 'navy' : 'amber');
      return `<div style="margin-bottom:12px;">
        <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:5px;">
          <span style="font-weight:600;color:#0b1b3b;">${lbl}</span>
          <span style="font-weight:700;color:${val < 3 ? '#b45309' : '#059669'};">${val} / 5</span>
        </div>
        <div class="progress-track"><div class="progress-fill ${cls}" style="width:${pct}%"></div></div>
      </div>`;
    }).join('');
  },
};
