// FirstGear 3D Automotive Canvas Engine — Zero Dependencies, Hardware Accelerated
// 1. mountHeroRoad(canvas): Bright luxury 3D winding road + moving dual-control sedan with scroll-driven perspective
// 2. mountCarViewer(canvas, opts): Interactive 360° drag-to-orbit 3D sedan / scooter showroom

window.FG_3D = (function () {
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function lerp(a, b, t) { return a + (b - a) * t; }

  // Helper: parse hex to RGB
  function hexToRgb(hex) {
    const clean = hex.replace('#', '');
    const n = parseInt(clean, 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  function shade(hex, f) {
    const [r, g, b] = hexToRgb(hex);
    return `rgb(${clamp(Math.round(r * f), 0, 255)}, ${clamp(Math.round(g * f), 0, 255)}, ${clamp(Math.round(b * f), 0, 255)})`;
  }
  function rgba(hex, a) {
    const [r, g, b] = hexToRgb(hex);
    return `rgba(${r}, ${g}, ${b}, ${a})`;
  }

  // Build simple 3D math helpers for orbit viewer
  function rotY(p, a) {
    const c = Math.cos(a), s = Math.sin(a);
    return [p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c];
  }
  function rotX(p, a) {
    const c = Math.cos(a), s = Math.sin(a);
    return [p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c];
  }
  function norm(v) {
    const m = Math.hypot(v[0], v[1], v[2]) || 1;
    return [v[0] / m, v[1] / m, v[2] / m];
  }
  function cross(a, b) {
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  }
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }

  // Sculpted luxury sedan prism faces (local coords: X=width, Y=up, Z=length +forward)
  function buildSedanMesh() {
    const faces = [];
    const addQuad = (a, b, c, d, mat) => faces.push({ pts: [a, b, c, d], mat });
    const addBox = (x0, x1, y0, y1, z0, z1, mat) => {
      addQuad([x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1], mat); // top
      addQuad([x0, y0, z1], [x1, y0, z1], [x1, y0, z0], [x0, y0, z0], mat); // bottom
      addQuad([x0, y0, z1], [x0, y1, z1], [x1, y1, z1], [x1, y0, z1], mat); // front
      addQuad([x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z0], mat); // rear
      addQuad([x1, y0, z1], [x1, y1, z1], [x1, y1, z0], [x1, y0, z0], mat); // right
      addQuad([x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1], mat); // left
    };

    // Lower chassis & sculpted hood / trunk profile
    const profile = [
      { z: -2.05, yB: 0.30, yT: 0.88, w: 0.84 },
      { z: -1.78, yB: 0.25, yT: 0.96, w: 0.92 },
      { z: -0.95, yB: 0.23, yT: 1.00, w: 0.95 },
      { z:  0.75, yB: 0.23, yT: 0.97, w: 0.95 },
      { z:  1.72, yB: 0.24, yT: 0.80, w: 0.90 },
      { z:  2.08, yB: 0.28, yT: 0.62, w: 0.78 },
    ];
    for (let i = 0; i < profile.length - 1; i++) {
      const p0 = profile[i], p1 = profile[i + 1];
      // Top surface (hood / beltline / trunk)
      addQuad([-p0.w, p0.yT, p0.z], [p0.w, p0.yT, p0.z], [p1.w, p1.yT, p1.z], [-p1.w, p1.yT, p1.z], 'body');
      // Bottom undertray
      addQuad([-p1.w, p1.yB, p1.z], [p1.w, p1.yB, p1.z], [p0.w, p0.yB, p0.z], [-p0.w, p0.yB, p0.z], 'trim');
      // Right side
      addQuad([p1.w, p1.yB, p1.z], [p1.w, p1.yT, p1.z], [p0.w, p0.yT, p0.z], [p0.w, p0.yB, p0.z], 'body');
      // Left side
      addQuad([-p0.w, p0.yB, p0.z], [-p0.w, p0.yT, p0.z], [-p1.w, p1.yT, p1.z], [-p1.w, p1.yB, p1.z], 'body');
    }
    // Front fascia & rear bumper caps
    const pf = profile[profile.length - 1], pr = profile[0];
    addQuad([-pf.w, pf.yB, pf.z], [-pf.w, pf.yT, pf.z], [pf.w, pf.yT, pf.z], [pf.w, pf.yB, pf.z], 'body');
    addQuad([pr.w, pr.yB, pr.z], [pr.w, pr.yT, pr.z], [-pr.w, pr.yT, pr.z], [-pr.w, pr.yB, pr.z], 'body');

    // Front grille accent
    addQuad([-0.46, 0.34, 2.09], [-0.46, 0.50, 2.09], [0.46, 0.50, 2.09], [0.46, 0.34, 2.09], 'trim');
    // Headlights (LED DRLs)
    addQuad([0.48, 0.50, 2.09], [0.76, 0.54, 2.05], [0.74, 0.60, 2.02], [0.48, 0.58, 2.08], 'headlight');
    addQuad([-0.76, 0.54, 2.05], [-0.48, 0.50, 2.09], [-0.48, 0.58, 2.08], [-0.74, 0.60, 2.02], 'headlight');
    // Rear full-width LED lightbar
    addQuad([0.78, 0.72, -2.06], [0.78, 0.80, -2.06], [-0.78, 0.80, -2.06], [-0.78, 0.72, -2.06], 'taillight');

    // Sleek coupe-like glass greenhouse cabin
    const gBot = { zR: -1.42, zF: 0.78, y: 0.98, w: 0.84 };
    const gTop = { zR: -0.92, zF: 0.16, y: 1.44, w: 0.68 };
    // Panoramic roof
    addQuad([-gTop.w, gTop.y, gTop.zR], [gTop.w, gTop.y, gTop.zR], [gTop.w, gTop.y, gTop.zF], [-gTop.w, gTop.y, gTop.zF], 'roof');
    // Windshield
    addQuad([-gTop.w, gTop.y, gTop.zF], [gTop.w, gTop.y, gTop.zF], [gBot.w, gBot.y, gBot.zF], [-gBot.w, gBot.y, gBot.zF], 'glass');
    // Rear window
    addQuad([gTop.w, gTop.y, gTop.zR], [-gTop.w, gTop.y, gTop.zR], [-gBot.w, gBot.y, gBot.zR], [gBot.w, gBot.y, gBot.zR], 'glass');
    // Side windows
    addQuad([gBot.w, gBot.y, gBot.zF], [gTop.w, gTop.y, gTop.zF], [gTop.w, gTop.y, gTop.zR], [gBot.w, gBot.y, gBot.zR], 'glass');
    addQuad([-gBot.w, gBot.y, gBot.zR], [-gTop.w, gTop.y, gTop.zR], [-gTop.w, gTop.y, gTop.zF], [-gBot.w, gBot.y, gBot.zF], 'glass');

    // Side mirrors
    addBox(0.84, 1.06, 0.94, 1.04, 0.44, 0.60, 'body');
    addBox(-1.06, -0.84, 0.94, 1.04, 0.44, 0.60, 'body');

    // Subtle roof-mounted FirstGear Driving School beacon bar
    addBox(-0.34, 0.34, 1.44, 1.56, -0.38, -0.18, 'beacon');

    // 4 sculpted 3D wheels (octagonal cylinders)
    const wheelCoords = [
      [0.92, 0.34, 1.24], [-0.92, 0.34, 1.24],
      [0.92, 0.34, -1.24], [-0.92, 0.34, -1.24],
    ];
    const segs = 12, rTire = 0.33, halfW = 0.12;
    for (const [wx, wy, wz] of wheelCoords) {
      const signX = wx > 0 ? 1 : -1;
      const outer = [], inner = [], rimOuter = [];
      for (let i = 0; i < segs; i++) {
        const th = (i / segs) * Math.PI * 2;
        const py = wy + Math.sin(th) * rTire;
        const pz = wz + Math.cos(th) * rTire;
        outer.push([wx + halfW * signX, py, pz]);
        inner.push([wx - halfW * signX, py, pz]);
        rimOuter.push([wx + (halfW + 0.01) * signX, wy + Math.sin(th) * (rTire * 0.62), wz + Math.cos(th) * (rTire * 0.62)]);
      }
      for (let i = 0; i < segs; i++) {
        const j = (i + 1) % segs;
        addQuad(outer[i], outer[j], inner[j], inner[i], 'tire');
      }
      faces.push({ pts: signX > 0 ? outer : [...outer].reverse(), mat: 'tire' });
      faces.push({ pts: signX > 0 ? rimOuter : [...rimOuter].reverse(), mat: 'rim' });
    }
    return faces;
  }

  // Stylized modern city scooter mesh for the interactive 3D showroom
  function buildScooterMesh() {
    const faces = [];
    const addQuad = (a, b, c, d, mat) => faces.push({ pts: [a, b, c, d], mat });
    const addBox = (x0, x1, y0, y1, z0, z1, mat) => {
      addQuad([x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1], mat);
      addQuad([x0, y0, z1], [x1, y0, z1], [x1, y0, z0], [x0, y0, z0], mat);
      addQuad([x0, y0, z1], [x0, y1, z1], [x1, y1, z1], [x1, y0, z1], mat);
      addQuad([x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z0], mat);
      addQuad([x1, y0, z1], [x1, y1, z1], [x1, y1, z0], [x1, y0, z0], mat);
      addQuad([x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1], mat);
    };
    addBox(-0.28, 0.28, 0.24, 0.36, -0.75, 0.65, 'trim'); // floorboard
    addBox(-0.32, 0.32, 0.34, 0.88, -1.05, -0.15, 'body'); // rear cowl
    addBox(-0.22, 0.22, 0.88, 1.00, -0.95, -0.12, 'trim'); // seat
    addBox(-0.26, 0.26, 0.32, 1.18, 0.50, 0.82, 'body'); // front apron
    addBox(-0.22, 0.22, 1.18, 1.38, 0.44, 0.72, 'body'); // headlamp cowl
    addBox(-0.48, 0.48, 1.24, 1.30, 0.48, 0.58, 'trim'); // handlebars
    addQuad([-0.14, 1.22, 0.73], [-0.14, 1.34, 0.73], [0.14, 1.34, 0.73], [0.14, 1.22, 0.73], 'headlight');
    addQuad([0.18, 0.72, -1.06], [0.18, 0.82, -1.06], [-0.18, 0.82, -1.06], [-0.18, 0.72, -1.06], 'taillight');
    addQuad([-0.18, 1.38, 0.62], [0.18, 1.38, 0.62], [0.15, 1.66, 0.48], [-0.15, 1.66, 0.48], 'glass'); // windshield

    for (const wz of [0.80, -0.82]) {
      const segs = 12, r = 0.27, hw = 0.08;
      const sideL = [], sideR = [], rimR = [];
      for (let i = 0; i < segs; i++) {
        const th = (i / segs) * Math.PI * 2;
        sideR.push([hw, r + Math.sin(th) * r, wz + Math.cos(th) * r]);
        sideL.push([-hw, r + Math.sin(th) * r, wz + Math.cos(th) * r]);
        rimR.push([hw + 0.01, r + Math.sin(th) * r * 0.58, wz + Math.cos(th) * r * 0.58]);
      }
      for (let i = 0; i < segs; i++) {
        const j = (i + 1) % segs;
        addQuad(sideR[i], sideR[j], sideL[j], sideL[i], 'tire');
      }
      faces.push({ pts: sideR, mat: 'tire' });
      faces.push({ pts: [...sideL].reverse(), mat: 'tire' });
      faces.push({ pts: rimR, mat: 'rim' });
    }
    return faces;
  }

  function renderMesh(ctx, w, h, faces, yaw, pitch, scale, cyOffset, opts) {
    const bodyColor = opts.color || '#2563eb';
    const lightsOn = opts.lights !== false;
    const camDist = 6.4;
    const cx = w * 0.5;
    const cy = h * 0.56 + (cyOffset || 0);
    const lightDir = norm([0.45, 0.85, 0.55]);

    const projected = [];
    for (const f of faces) {
      const tp = f.pts.map(p => rotX(rotY(p, yaw), pitch));
      const e1 = [tp[1][0] - tp[0][0], tp[1][1] - tp[0][1], tp[1][2] - tp[0][2]];
      const e2 = [tp[2][0] - tp[0][0], tp[2][1] - tp[0][1], tp[2][2] - tp[0][2]];
      const n = norm(cross(e1, e2));
      const avgZ = tp.reduce((s, p) => s + p[2], 0) / tp.length;

      // Painter's depth + diffuse lighting
      const diff = clamp(dot(n, lightDir), 0, 1);
      const spec = Math.pow(clamp(dot(n, norm([0.2, 0.9, 0.8])), 0, 1), 16);
      const pts2d = tp.map(p => {
        const persp = camDist / (camDist - p[2]);
        return [cx + p[0] * scale * persp, cy - (p[1] - 0.65) * scale * persp];
      });

      let fill = '#ccc', stroke = 'rgba(11,27,59,0.06)';
      if (f.mat === 'body') {
        fill = shade(bodyColor, 0.72 + diff * 0.42 + spec * 0.16);
        stroke = rgba(bodyColor, 0.28);
      } else if (f.mat === 'roof') {
        fill = `rgba(190, 214, 245, ${0.88 + spec * 0.1})`;
        stroke = 'rgba(11,27,59,0.14)';
      } else if (f.mat === 'glass') {
        fill = `rgba(${Math.round(145 + spec * 80)}, ${Math.round(188 + spec * 55)}, ${Math.round(238 + spec * 15)}, 0.82)`;
        stroke = 'rgba(11,27,59,0.22)';
      } else if (f.mat === 'trim') {
        fill = shade('#1e293b', 0.85 + diff * 0.4);
        stroke = 'rgba(15,23,42,0.2)';
      } else if (f.mat === 'tire') {
        fill = shade('#172133', 0.9 + diff * 0.3);
        stroke = 'rgba(11,27,59,0.35)';
      } else if (f.mat === 'rim') {
        fill = shade('#e2e8f0', 0.82 + diff * 0.28);
        stroke = '#94a3b8';
      } else if (f.mat === 'beacon') {
        fill = '#10b981';
        stroke = '#047857';
      } else if (f.mat === 'headlight') {
        fill = lightsOn ? '#fef9c3' : '#e2e8f0';
        stroke = lightsOn ? '#60a5fa' : '#94a3b8';
      } else if (f.mat === 'taillight') {
        fill = lightsOn ? '#ef4444' : '#fca5a5';
        stroke = '#b91c1c';
      }

      projected.push({ pts2d, avgZ, fill, stroke, mat: f.mat });
    }

    projected.sort((a, b) => a.avgZ - b.avgZ);
    for (const p of projected) {
      ctx.beginPath();
      p.pts2d.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
      ctx.closePath();
      ctx.fillStyle = p.fill;
      ctx.fill();
      ctx.lineWidth = p.mat === 'glass' ? 1.1 : 0.7;
      ctx.strokeStyle = p.stroke;
      ctx.stroke();
    }
  }

  // ---- Interactive 360° Orbit Car Viewer ----
  function mountCarViewer(canvas, initialOpts = {}) {
    if (!canvas) return null;
    const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const ctx = canvas.getContext('2d');
    const state = {
      type: initialOpts.type || 'sedan',
      color: initialOpts.color || '#2563eb',
      lights: initialOpts.lights !== false,
      autoSpin: true,
      yaw: 0.72,
      pitch: 0.22,
      targetYaw: 0.72,
      targetPitch: 0.22,
      hotspots: Boolean(initialOpts.hotspots),
      dragging: false,
      lastX: 0,
      lastY: 0,
      raf: null,
    };
    const sedanMesh = buildSedanMesh();
    const scooterMesh = buildScooterMesh();

    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      canvas.width = Math.round(rect.width * dpr);
      canvas.height = Math.round(rect.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function draw() {
      const rect = canvas.getBoundingClientRect();
      const w = rect.width, h = rect.height;
      if (!w || !h) return;
      ctx.clearRect(0, 0, w, h);

      // Soft studio ice-blue floor gradient + reflective ring
      const bg = ctx.createRadialGradient(w * 0.5, h * 0.35, 10, w * 0.5, h * 0.55, w * 0.65);
      bg.addColorStop(0, '#ffffff');
      bg.addColorStop(0.55, '#f0f6fe');
      bg.addColorStop(1, '#e1ecfa');
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, w, h);

      // Turntable ellipse shadow
      ctx.save();
      ctx.translate(w * 0.5, h * 0.73);
      ctx.strokeStyle = 'rgba(37, 99, 235, 0.16)';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.ellipse(0, 0, Math.min(w * 0.38, 210), Math.min(h * 0.11, 36), 0, 0, Math.PI * 2);
      ctx.stroke();

      const sh = ctx.createRadialGradient(0, 0, 12, 0, 0, Math.min(w * 0.32, 165));
      sh.addColorStop(0, 'rgba(11, 27, 59, 0.22)');
      sh.addColorStop(0.6, 'rgba(37, 99, 235, 0.09)');
      sh.addColorStop(1, 'rgba(37, 99, 235, 0)');
      ctx.fillStyle = sh;
      ctx.beginPath();
      ctx.ellipse(0, 2, Math.min(w * 0.32, 165), Math.min(h * 0.085, 28), 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();

      const mesh = state.type === 'scooter' ? scooterMesh : sedanMesh;
      const scale = Math.min(w, h) * (state.type === 'scooter' ? 0.32 : 0.29);
      renderMesh(ctx, w, h, mesh, state.yaw, state.pitch, scale, state.type === 'scooter' ? 28 : 10, state);

      // Subtle floating HUD callout dots if cutaway hotspots enabled
      if (state.hotspots && state.type === 'sedan') {
        const callouts = [
          { pt: [0.35, 0.90, 0.45], label: 'Dual-Control Brake' },
          { pt: [0.0, 1.56, -0.28], label: 'Live GPS Roof Unit' },
          { pt: [0.75, 0.56, 1.95], label: 'LED Safety DRLs' },
        ];
        const camDist = 6.4;
        const cx = w * 0.5, cy = h * 0.56 + 10;
        for (const c of callouts) {
          const p = rotX(rotY(c.pt, state.yaw), state.pitch);
          const persp = camDist / (camDist - p[2]);
          const sx = cx + p[0] * scale * persp;
          const sy = cy - (p[1] - 0.65) * scale * persp;
          ctx.beginPath(); ctx.arc(sx, sy, 5, 0, Math.PI * 2);
          ctx.fillStyle = '#10b981'; ctx.fill();
          ctx.lineWidth = 2; ctx.strokeStyle = '#ffffff'; ctx.stroke();
          ctx.font = '600 11px Segoe UI, system-ui, sans-serif';
          const tw = ctx.measureText(c.label).width;
          ctx.fillStyle = 'rgba(255,255,255,0.92)';
          ctx.beginPath();
          ctx.roundRect(sx + 9, sy - 11, tw + 14, 22, 6);
          ctx.fill();
          ctx.strokeStyle = 'rgba(37,99,235,0.22)'; ctx.lineWidth = 1; ctx.stroke();
          ctx.fillStyle = '#0b1b3b';
          ctx.fillText(c.label, sx + 16, sy + 4);
        }
      }
    }

    function tick() {
      if (!document.body.contains(canvas)) return;
      if (prefersReduced) { draw(); return; }
      if (state.autoSpin && !state.dragging) state.targetYaw += 0.0045;
      state.yaw = lerp(state.yaw, state.targetYaw, 0.12);
      state.pitch = lerp(state.pitch, state.targetPitch, 0.12);
      draw();
      state.raf = requestAnimationFrame(tick);
    }

    canvas.addEventListener('pointerdown', (e) => {
      state.dragging = true; state.autoSpin = false;
      state.lastX = e.clientX; state.lastY = e.clientY;
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener('pointermove', (e) => {
      if (!state.dragging) return;
      state.targetYaw += (e.clientX - state.lastX) * 0.012;
      state.targetPitch = clamp(state.targetPitch + (e.clientY - state.lastY) * 0.006, 0.04, 0.62);
      state.lastX = e.clientX; state.lastY = e.clientY;
    });
    canvas.addEventListener('pointerup', () => { state.dragging = false; });
    window.addEventListener('resize', resize);

    resize();
    tick();

    return {
      setColor(hex) { state.color = hex; },
      setType(t) { state.type = t; },
      setLights(on) { state.lights = on; },
      setHotspots(on) { state.hotspots = on; },
      destroy() { if (state.raf) cancelAnimationFrame(state.raf); window.removeEventListener('resize', resize); },
    };
  }

  // ---- Hero 3D Winding Road Scene with Moving Sedan & Scroll Transition ----
  function mountHeroRoad(canvas) {
    if (!canvas) return null;
    const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const ctx = canvas.getContext('2d');
    const sedan = buildSedanMesh();
    let scrollT = 0;
    let timeT = 0;
    let raf = null;

    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      canvas.width = Math.round(rect.width * dpr);
      canvas.height = Math.round(rect.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function roadCenterX(zNorm, w, phase) {
      // Smooth S-curve winding toward horizon, modulated gently by scroll
      const amp = w * (0.14 + scrollT * 0.05);
      return w * 0.56 + Math.sin(zNorm * 3.1 + phase * 0.45 + scrollT * 1.4) * amp * Math.pow(zNorm, 0.9);
    }

    function drawFrame() {
      const rect = canvas.getBoundingClientRect();
      const w = rect.width, h = rect.height;
      if (!w || !h) return;

      // 1. Bright luxury sky -> soft ice-blue horizon
      const sky = ctx.createLinearGradient(0, 0, 0, h);
      sky.addColorStop(0, '#eef5fd');
      sky.addColorStop(0.42, '#f8fbff');
      sky.addColorStop(0.62, '#e8f1fc');
      sky.addColorStop(1, '#f4f8fd');
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, w, h);

      // Soft sun glow behind the distant ridge
      const sun = ctx.createRadialGradient(w * 0.64, h * 0.28, 10, w * 0.64, h * 0.28, Math.max(w * 0.35, 280));
      sun.addColorStop(0, 'rgba(255,255,255,0.98)');
      sun.addColorStop(0.4, 'rgba(147,197,253,0.22)');
      sun.addColorStop(1, 'rgba(239,246,255,0)');
      ctx.fillStyle = sun;
      ctx.fillRect(0, 0, w, h);

      const horizonY = h * (0.40 - scrollT * 0.04);

      // Minimal soft architectural hills in background
      ctx.fillStyle = '#e5eef9';
      ctx.beginPath();
      ctx.moveTo(0, horizonY + 40);
      for (let x = 0; x <= w; x += 24) {
        const y = horizonY + Math.sin(x * 0.0045 + 1.2) * 26 + Math.cos(x * 0.009) * 14 - 16;
        ctx.lineTo(x, y);
      }
      ctx.lineTo(w, h); ctx.lineTo(0, h); ctx.closePath(); ctx.fill();

      ctx.fillStyle = '#eef4fc';
      ctx.beginPath();
      ctx.moveTo(0, horizonY + 25);
      for (let x = 0; x <= w; x += 24) {
        const y = horizonY + Math.cos(x * 0.006 + scrollT * 0.8) * 18 + 8;
        ctx.lineTo(x, y);
      }
      ctx.lineTo(w, h); ctx.lineTo(0, h); ctx.closePath(); ctx.fill();

      // 2. Smooth 3D Winding Ribbon Road from horizon (z=0) to foreground (z=1)
      const steps = 64;
      const roadPtsL = [], roadPtsR = [], centerPts = [], zArr = [];
      for (let i = 0; i <= steps; i++) {
        const u = i / steps;
        const z = Math.pow(u, 2.15); // perspective depth compression
        const y = horizonY + z * (h - horizonY + 30);
        const halfW = (18 + z * Math.min(w * 0.34, 340));
        const cx = roadCenterX(1 - u, w, timeT * 0.35);
        zArr.push({ u, z, y, cx, halfW });
        roadPtsL.push([cx - halfW, y]);
        roadPtsR.push([cx + halfW, y]);
        centerPts.push([cx, y]);
      }

      // Road outer silver curb glow
      ctx.beginPath();
      roadPtsL.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x - 10, y) : ctx.lineTo(x - 10 - i * 0.25, y)));
      for (let i = roadPtsR.length - 1; i >= 0; i--) ctx.lineTo(roadPtsR[i][0] + 10 + i * 0.25, roadPtsR[i][1]);
      ctx.closePath();
      ctx.fillStyle = '#dce7f5';
      ctx.fill();

      // Road asphalt surface (bright luxury slate-silver)
      const roadGrad = ctx.createLinearGradient(0, horizonY, 0, h);
      roadGrad.addColorStop(0, '#c8d7eb');
      roadGrad.addColorStop(0.35, '#9ab2d1');
      roadGrad.addColorStop(1, '#587195');
      ctx.beginPath();
      roadPtsL.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
      for (let i = roadPtsR.length - 1; i >= 0; i--) ctx.lineTo(roadPtsR[i][0], roadPtsR[i][1]);
      ctx.closePath();
      ctx.fillStyle = roadGrad;
      ctx.fill();

      // Electric-blue edge strips
      for (const pts of [roadPtsL, roadPtsR]) {
        ctx.beginPath();
        pts.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
        ctx.strokeStyle = 'rgba(255,255,255,0.85)';
        ctx.lineWidth = 3;
        ctx.stroke();
      }

      // Animated dashed center markings rushing past
      const dashOffset = (timeT * 2.2) % 1;
      for (let i = 4; i < steps - 1; i++) {
        const seg = (i + dashOffset * 4) % 5;
        if (seg < 2.2) {
          const a = zArr[i], b = zArr[i + 1];
          ctx.beginPath();
          ctx.moveTo(a.cx, a.y);
          ctx.lineTo(b.cx, b.y);
          ctx.strokeStyle = `rgba(255,255,255,${clamp(0.25 + a.z * 0.7, 0.25, 0.92)})`;
          ctx.lineWidth = 1.2 + a.z * 4.5;
          ctx.stroke();
        }
      }

      // Drifting minimal roadside light-blue pylons & geometric trees
      for (let k = 0; k < 10; k++) {
        const uRaw = ((k / 10) + timeT * 0.085) % 1;
        const idx = clamp(Math.floor(uRaw * steps), 2, steps - 1);
        const s = zArr[idx];
        const treeSize = 10 + s.z * 46;
        const side = k % 2 === 0 ? -1 : 1;
        const tx = s.cx + side * (s.halfW + 26 + s.z * 68);
        const ty = s.y;

        // Soft shadow
        ctx.fillStyle = `rgba(11, 27, 59, ${0.06 + s.z * 0.08})`;
        ctx.beginPath();
        ctx.ellipse(tx + 8, ty + 2, treeSize * 0.55, treeSize * 0.16, 0, 0, Math.PI * 2);
        ctx.fill();

        // Modern minimal street light pole / tree silhouette
        if (k % 3 === 0) {
          ctx.strokeStyle = '#94a3b8';
          ctx.lineWidth = Math.max(1.2, s.z * 3);
          ctx.beginPath();
          ctx.moveTo(tx, ty);
          ctx.lineTo(tx, ty - treeSize * 1.4);
          ctx.lineTo(tx - side * treeSize * 0.35, ty - treeSize * 1.4);
          ctx.stroke();
          ctx.fillStyle = '#60a5fa';
          ctx.beginPath();
          ctx.arc(tx - side * treeSize * 0.35, ty - treeSize * 1.4, Math.max(2, s.z * 4.5), 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.fillStyle = '#cbd5e1';
          ctx.fillRect(tx - treeSize * 0.06, ty - treeSize * 0.45, treeSize * 0.12, treeSize * 0.45);
          const tg = ctx.createRadialGradient(tx - treeSize * 0.12, ty - treeSize * 0.72, 2, tx, ty - treeSize * 0.62, treeSize * 0.55);
          tg.addColorStop(0, '#d1fae5');
          tg.addColorStop(1, '#34d399');
          ctx.fillStyle = tg;
          ctx.beginPath();
          ctx.arc(tx, ty - treeSize * 0.65, treeSize * 0.42, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // 3. Position our 3D Luxury Sedan on the road tangent!
      const carIdx = clamp(Math.floor(steps * (0.76 - scrollT * 0.08)), 30, steps - 6);
      const cA = zArr[carIdx];
      const cB = zArr[carIdx - 3];
      const dx = cB.cx - cA.cx;
      const steerYaw = Math.PI + clamp(dx * 0.012, -0.35, 0.35) + Math.sin(timeT * 0.8) * 0.03;

      // Ground contact shadow + soft electric-blue reflection under car
      ctx.save();
      const carScale = clamp(Math.min(w * 0.115, 115) * (0.75 + cA.z * 0.42), 56, 128);
      ctx.translate(cA.cx, cA.y + 8);
      const gSh = ctx.createRadialGradient(0, 0, 8, 0, 0, carScale * 1.15);
      gSh.addColorStop(0, 'rgba(11,27,59,0.42)');
      gSh.addColorStop(0.5, 'rgba(37,99,235,0.16)');
      gSh.addColorStop(1, 'rgba(37,99,235,0)');
      ctx.fillStyle = gSh;
      ctx.beginPath();
      ctx.ellipse(0, 2, carScale * 1.15, carScale * 0.28, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();

      // Render sculpted 3D sedan floating subtly along road height
      const bob = Math.sin(timeT * 5.2) * 1.2;
      renderMesh(
        ctx,
        w,
        h,
        sedan,
        steerYaw,
        0.16 + scrollT * 0.06,
        carScale,
        (cA.y - h * 0.56) - 24 + bob,
        { color: '#2563eb', lights: true }
      );
      // Offset car horizontally onto the road center cleanly via second transform:
    }

    // Re-draw helper that translates the car directly to cA.cx cleanly
    function drawSceneClean() {
      const rect = canvas.getBoundingClientRect();
      const w = rect.width, h = rect.height;
      if (!w || !h) return;

      // Sky & ambient ice-blue environment
      const sky = ctx.createLinearGradient(0, 0, 0, h);
      sky.addColorStop(0, '#eef5fe');
      sky.addColorStop(0.42, '#f9fcff');
      sky.addColorStop(0.65, '#e6f0fc');
      sky.addColorStop(1, '#f4f8fe');
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, w, h);

      // Luminous sun orb
      const sunX = w * 0.68, sunY = h * 0.26;
      const sun = ctx.createRadialGradient(sunX, sunY, 12, sunX, sunY, Math.max(w * 0.34, 280));
      sun.addColorStop(0, 'rgba(255,255,255,1)');
      sun.addColorStop(0.35, 'rgba(147,197,253,0.28)');
      sun.addColorStop(1, 'rgba(239,246,255,0)');
      ctx.fillStyle = sun;
      ctx.fillRect(0, 0, w, h);

      const horizonY = h * (0.41 - scrollT * 0.05);

      // Distant soft luxury hills
      ctx.fillStyle = '#e1ecfa';
      ctx.beginPath();
      ctx.moveTo(0, horizonY + 50);
      for (let x = 0; x <= w; x += 28) {
        ctx.lineTo(x, horizonY + Math.sin(x * 0.004 + 0.9) * 28 + Math.cos(x * 0.009) * 12 - 18);
      }
      ctx.lineTo(w, h); ctx.lineTo(0, h); ctx.closePath(); ctx.fill();

      ctx.fillStyle = '#edf3fc';
      ctx.beginPath();
      ctx.moveTo(0, horizonY + 30);
      for (let x = 0; x <= w; x += 28) {
        ctx.lineTo(x, horizonY + Math.cos(x * 0.0055 + scrollT * 0.7) * 16 + 10);
      }
      ctx.lineTo(w, h); ctx.lineTo(0, h); ctx.closePath(); ctx.fill();

      // Perspective winding road ribbon
      const steps = 64;
      const roadL = [], roadR = [], segs = [];
      const baseShift = w >= 920 ? w * 0.64 : w * 0.50;
      for (let i = 0; i <= steps; i++) {
        const u = i / steps;
        const z = Math.pow(u, 2.05);
        const y = horizonY + z * (h - horizonY + 26);
        const halfW = 14 + z * Math.min(w * 0.25, 250);
        const curve = Math.sin((1 - u) * 3.4 + timeT * 0.28 + scrollT * 1.5) * (w * 0.11) * (1 - z * 0.55);
        const cx = baseShift + curve;
        segs.push({ u, z, y, cx, halfW });
        roadL.push([cx - halfW, y]);
        roadR.push([cx + halfW, y]);
      }

      // Soft silver shoulder
      ctx.beginPath();
      roadL.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x - 10, y) : ctx.lineTo(x - 10 - i * 0.25, y)));
      for (let i = roadR.length - 1; i >= 0; i--) ctx.lineTo(roadR[i][0] + 10 + i * 0.25, roadR[i][1]);
      ctx.closePath();
      ctx.fillStyle = '#dbe7f6';
      ctx.fill();

      // Glossy light-slate road deck
      const rGrad = ctx.createLinearGradient(0, horizonY, 0, h);
      rGrad.addColorStop(0, '#c8d8ed');
      rGrad.addColorStop(0.4, '#8aa5c9');
      rGrad.addColorStop(1, '#4c678d');
      ctx.beginPath();
      roadL.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
      for (let i = roadR.length - 1; i >= 0; i--) ctx.lineTo(roadR[i][0], roadR[i][1]);
      ctx.closePath();
      ctx.fillStyle = rGrad;
      ctx.fill();

      // Crisp white edge lines
      for (const pts of [roadL, roadR]) {
        ctx.beginPath();
        pts.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
        ctx.strokeStyle = 'rgba(255,255,255,0.88)';
        ctx.lineWidth = 2.6;
        ctx.stroke();
      }

      // Moving dashed lane markers
      const dashOff = (timeT * 2.8) % 5;
      for (let i = 4; i < steps - 1; i++) {
        if ((i - dashOff + 50) % 5 < 2.1) {
          const a = segs[i], b = segs[i + 1];
          ctx.beginPath();
          ctx.moveTo(a.cx, a.y);
          ctx.lineTo(b.cx, b.y);
          ctx.strokeStyle = `rgba(255,255,255,${clamp(0.28 + a.z * 0.68, 0.28, 0.92)})`;
          ctx.lineWidth = 1.2 + a.z * 4;
          ctx.stroke();
        }
      }

      // Minimal roadside trees & electric-blue light poles
      for (let k = 0; k < 10; k++) {
        const u = ((k / 10) + timeT * 0.09) % 1;
        const s = segs[clamp(Math.floor(u * steps), 2, steps - 1)];
        const side = k % 2 === 0 ? -1 : 1;
        const sz = 10 + s.z * 44;
        const tx = s.cx + side * (s.halfW + 24 + s.z * 58);
        const ty = s.y;

        ctx.fillStyle = `rgba(11,27,59,${0.05 + s.z * 0.08})`;
        ctx.beginPath(); ctx.ellipse(tx + 6, ty + 2, sz * 0.5, sz * 0.14, 0, 0, Math.PI * 2); ctx.fill();

        if (k % 3 === 0) {
          ctx.strokeStyle = '#94a3b8';
          ctx.lineWidth = Math.max(1.2, s.z * 2.8);
          ctx.beginPath(); ctx.moveTo(tx, ty); ctx.lineTo(tx, ty - sz * 1.45); ctx.lineTo(tx - side * sz * 0.34, ty - sz * 1.45); ctx.stroke();
          ctx.fillStyle = '#3b82f6';
          ctx.beginPath(); ctx.arc(tx - side * sz * 0.34, ty - sz * 1.45, Math.max(2, s.z * 4.2), 0, Math.PI * 2); ctx.fill();
        } else {
          ctx.fillStyle = '#cbd5e1';
          ctx.fillRect(tx - sz * 0.06, ty - sz * 0.42, sz * 0.12, sz * 0.42);
          const tg = ctx.createRadialGradient(tx - sz * 0.12, ty - sz * 0.72, 2, tx, ty - sz * 0.62, sz * 0.55);
          tg.addColorStop(0, '#ecfdf5');
          tg.addColorStop(0.55, '#6ee7b7');
          tg.addColorStop(1, '#10b981');
          ctx.fillStyle = tg;
          ctx.beginPath(); ctx.arc(tx, ty - sz * 0.62, sz * 0.4, 0, Math.PI * 2); ctx.fill();
        }
      }

      // Draw 3D Sedan centered accurately on road curve!
      const carIdx = clamp(Math.floor(steps * (0.78 - scrollT * 0.10)), 32, steps - 5);
      const cA = segs[carIdx], cB = segs[carIdx - 4];
      const steerYaw = Math.PI + clamp((cB.cx - cA.cx) * 0.015, -0.32, 0.32) + Math.sin(timeT * 0.7) * 0.02;
      const carScale = clamp(Math.min(w * 0.095, 102) * (0.85 + cA.z * 0.35), 54, 118);
      const bob = Math.sin(timeT * 5.0) * 1.1;

      ctx.save();
      ctx.translate(cA.cx - w * 0.5, 0);
      // Soft contact shadow on road
      const sh = ctx.createRadialGradient(w * 0.5, cA.y + 4, 8, w * 0.5, cA.y + 4, carScale * 1.18);
      sh.addColorStop(0, 'rgba(11,27,59,0.44)');
      sh.addColorStop(0.55, 'rgba(37,99,235,0.16)');
      sh.addColorStop(1, 'rgba(37,99,235,0)');
      ctx.fillStyle = sh;
      ctx.beginPath();
      ctx.ellipse(w * 0.5, cA.y + 4, carScale * 1.18, carScale * 0.25, 0, 0, Math.PI * 2);
      ctx.fill();

      // Subtle mint headlight beam forward onto road
      const beam = ctx.createLinearGradient(w * 0.5, cA.y - 20, w * 0.5, cA.y - 120);
      beam.addColorStop(0, 'rgba(147,197,253,0.38)');
      beam.addColorStop(1, 'rgba(147,197,253,0)');
      ctx.fillStyle = beam;
      ctx.beginPath();
      ctx.moveTo(w * 0.5 - carScale * 0.45, cA.y - 16);
      ctx.lineTo(w * 0.5 + carScale * 0.45, cA.y - 16);
      ctx.lineTo(w * 0.5 + carScale * 1.1, cA.y - 130);
      ctx.lineTo(w * 0.5 - carScale * 1.1, cA.y - 130);
      ctx.closePath();
      ctx.fill();

      renderMesh(
        ctx,
        w,
        h,
        sedan,
        steerYaw,
        0.15 + scrollT * 0.05,
        carScale,
        (cA.y - h * 0.56) - 18 + bob,
        { color: '#2563eb', lights: true }
      );
      ctx.restore();
    }

    function onScroll() {
      scrollT = clamp(window.scrollY / Math.max(window.innerHeight, 600), 0, 1);
    }

    function tick() {
      if (!document.body.contains(canvas)) return;
      if (prefersReduced) { drawSceneClean(); return; }
      timeT += 0.016;
      drawSceneClean();
      raf = requestAnimationFrame(tick);
    }

    window.addEventListener('resize', resize);
    window.addEventListener('scroll', onScroll, { passive: true });
    resize();
    onScroll();
    tick();

    return {
      destroy() {
        if (raf) cancelAnimationFrame(raf);
        window.removeEventListener('resize', resize);
        window.removeEventListener('scroll', onScroll);
      },
    };
  }

  return { mountCarViewer, mountHeroRoad };
})();
