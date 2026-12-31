(() => {
  const ALGO_THEME = {
    nearest: {
      cls: "theme-amber",
      label: "TOWER · NEAREST",
      accent: "#f59e0b",
      glow: "rgba(245, 158, 11, 0.35)",
      cabTop: "#fcd34d",
      cabBot: "#d97706",
      badgeBg: "rgba(245, 158, 11, 0.28)",
      badgeText: "#fde68a",
    },
    round_robin: {
      cls: "theme-cyan",
      label: "TOWER · ROUND ROBIN",
      accent: "#06b6d4",
      glow: "rgba(6, 182, 212, 0.35)",
      cabTop: "#67e8f9",
      cabBot: "#0891b2",
      badgeBg: "rgba(6, 182, 212, 0.28)",
      badgeText: "#a5f3fc",
    },
    smart: {
      cls: "theme-violet",
      label: "TOWER · SMART DD",
      accent: "#8b5cf6",
      glow: "rgba(139, 92, 246, 0.42)",
      cabTop: "#c4b5fd",
      cabBot: "#7c3aed",
      badgeBg: "rgba(139, 92, 246, 0.32)",
      badgeText: "#ddd6fe",
    },
    esp32: {
      cls: "theme-emerald",
      label: "TOWER · ESP32-S3 HW",
      accent: "#10b981",
      glow: "rgba(16, 185, 129, 0.42)",
      cabTop: "#6ee7b7",
      cabBot: "#059669",
      badgeBg: "rgba(16, 185, 129, 0.28)",
      badgeText: "#a7f3d0",
    },
  };

  const TOD_PRESETS = {
    morning: { pattern: "up_peak", duration: 400, bodyClass: "tod-morning" },
    midday: { pattern: "mixed", duration: 450, bodyClass: "tod-midday" },
    evening: { pattern: "down_peak", duration: 400, bodyClass: "tod-evening" },
    night: { pattern: "uniform", duration: 600, bodyClass: "tod-night" },
  };

  const CONFIG_LABELS = {
    "tower.config.json": "🏢 Office Tower (4 Elevators)",
    "example.config.json": "⚡ Ariel Tower (Local + Express)",
    "residential.config.json": "🏠 Sunset Residence (2 Elevators)",
    "hospital.config.json": "🏥 Ariel Medical Center (3 Wide)",
  };

  const state = {
    data: null,
    playing: false,
    speed: 10,
    simTime: 0,
    maxDuration: 0,
    lastRafTs: null,
    panels: [],
  };

  const els = {
    navOverview: document.getElementById("nav-overview"),
    navSimulation: document.getElementById("nav-simulation"),
    homeView: document.getElementById("home-view"),
    simView: document.getElementById("sim-view"),
    btnLaunchRace: document.getElementById("btn-launch-race"),
    btnLaunchEsp32: document.getElementById("btn-launch-esp32"),
    btnLaunchCustom: document.getElementById("btn-launch-custom"),
    cfgSelect: document.getElementById("cfg-select"),
    todSelect: document.getElementById("tod-select"),
    loadSelect: document.getElementById("load-select"),
    modeSelect: document.getElementById("mode-select"),
    numElevators: document.getElementById("num-elevators"),
    numRequests: document.getElementById("num-requests"),
    durationS: document.getElementById("duration-s"),
    seedInput: document.getElementById("seed-input"),
    esp32Url: document.getElementById("esp32-url"),
    btnEspHealth: document.getElementById("btn-esp-health"),
    espDot: document.getElementById("esp-dot"),
    espStatusText: document.getElementById("esp-status-text"),
    btnRun: document.getElementById("btn-run"),
    btnToggleAdv: document.getElementById("btn-toggle-adv"),
    advDrawer: document.getElementById("advanced-drawer"),
    playbackBar: document.getElementById("playback-bar"),
    btnPlay: document.getElementById("btn-play"),
    btnReset: document.getElementById("btn-reset"),
    btnExportCsv: document.getElementById("btn-export-csv"),
    slider: document.getElementById("timeline-slider"),
    clockDisplay: document.getElementById("clock-display"),
    errorBanner: document.getElementById("error-banner"),
    compareBanner: document.getElementById("compare-banner"),
    stage: document.getElementById("stage"),
    btnGuide: document.getElementById("btn-guide"),
    guideModal: document.getElementById("guide-modal"),
    btnCloseGuide: document.getElementById("btn-close-guide"),
  };

  function showOverview() {
    pausePlayback();
    showError("");
    els.simView.classList.add("hidden");
    els.homeView.classList.remove("hidden");
    els.navOverview.classList.add("active");
    els.navSimulation.classList.remove("active");
  }

  function showSimulation() {
    els.homeView.classList.add("hidden");
    els.simView.classList.remove("hidden");
    els.navOverview.classList.remove("active");
    els.navSimulation.classList.add("active");
  }

  function showError(msg) {
    if (!msg) {
      els.errorBanner.classList.add("hidden");
      els.errorBanner.textContent = "";
      return;
    }
    els.errorBanner.textContent = msg;
    els.errorBanner.classList.remove("hidden");
  }

  function applyTimeOfDayTheme() {
    const todKey = els.todSelect.value || "morning";
    const tod = TOD_PRESETS[todKey] || TOD_PRESETS.morning;
    document.body.className = tod.bodyClass;
    els.durationS.value = String(tod.duration);
    if (window.CityScene) {
      window.CityScene.setTimeOfDay(todKey);
    }
  }

  async function loadMeta() {
    try {
      const res = await fetch("/api/meta");
      const meta = await res.json();
      els.cfgSelect.innerHTML = "";
      for (const cfg of meta.configs) {
        const opt = document.createElement("option");
        opt.value = cfg;
        opt.textContent = CONFIG_LABELS[cfg] || cfg;
        els.cfgSelect.appendChild(opt);
      }
      if (meta.configs.includes("tower.config.json")) {
        els.cfgSelect.value = "tower.config.json";
      }
    } catch (err) {
      showError(`Failed to load metadata: ${err}`);
    }
  }

  async function checkEsp32Health() {
    const url = els.esp32Url.value.trim();
    els.espDot.className = "dot dot-idle";
    els.espStatusText.textContent = "CHECKING…";
    try {
      const res = await fetch(`/api/esp32/health?url=${encodeURIComponent(url)}`);
      const info = await res.json();
      if (info.online) {
        els.espDot.className = "dot dot-ok";
        els.espStatusText.textContent = "ESP32 ONLINE";
      } else {
        els.espDot.className = "dot dot-err";
        els.espStatusText.textContent = "ESP32 OFFLINE";
      }
    } catch {
      els.espDot.className = "dot dot-err";
      els.espStatusText.textContent = "ESP32 ERROR";
    }
  }

  function selectedAlgos() {
    const mode = els.modeSelect.value;
    if (mode === "race3") return ["nearest", "round_robin", "smart"];
    if (mode === "smart_vs_nearest") return ["smart", "nearest"];
    if (mode === "esp32_vs_nearest") return ["esp32", "nearest"];
    return ["esp32"];
  }

  function findFrameIndex(frames, t) {
    let lo = 0;
    let hi = frames.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (frames[mid].t <= t) lo = mid;
      else hi = mid - 1;
    }
    return lo;
  }

  function interpolateFrame(frames, t) {
    if (!frames.length) return null;
    if (t <= frames[0].t) return frames[0];
    const last = frames[frames.length - 1];
    if (t >= last.t) return last;

    const idx = findFrameIndex(frames, t);
    const f0 = frames[idx];
    const f1 = frames[idx + 1];
    const span = f1.t - f0.t;
    const alpha = span > 1e-6 ? Math.min(1, Math.max(0, (t - f0.t) / span)) : 0;

    return {
      t,
      completed: f0.completed,
      rerequests: f0.rerequests,
      waiting: f0.waiting,
      elevators: f0.elevators.map((e0, i) => {
        const e1 = f1.elevators[i];
        const pos = e0.phase === "MOVING" ? e0.pos + (e1.pos - e0.pos) * alpha : e0.pos;
        return { ...e0, pos };
      }),
    };
  }

  const PERSON_JACKETS = ["#f97316", "#38bdf8", "#a855f7", "#10b981", "#f43f5e", "#eab308"];

  // Draw a lively miniature pedestrian (head, colorful jacket, legs, subtle sway)
  function drawPerson(ctx, x, bottomY, height, jacketColor, idx = 0) {
    const headR = Math.max(2.0, height * 0.2);
    const legH = height * 0.3;
    const bodyH = height * 0.42;
    const sway = Math.sin(performance.now() / 420 + idx * 1.7) * 0.6;

    // Legs
    ctx.strokeStyle = "#1e293b";
    ctx.lineWidth = Math.max(1.3, height * 0.12);
    ctx.beginPath();
    ctx.moveTo(x - 1.1, bottomY - legH);
    ctx.lineTo(x - 1.4 + sway * 0.5, bottomY);
    ctx.moveTo(x + 1.1, bottomY - legH);
    ctx.lineTo(x + 1.4 - sway * 0.5, bottomY);
    ctx.stroke();

    // Jacket / Shirt
    ctx.fillStyle = jacketColor;
    ctx.beginPath();
    ctx.roundRect(x - headR * 1.15, bottomY - legH - bodyH, headR * 2.3, bodyH + 1, 2);
    ctx.fill();

    // Head
    ctx.fillStyle = "#fde2c4";
    ctx.beginPath();
    ctx.arc(x + sway * 0.2, bottomY - legH - bodyH - headR - 0.5, headR, 0, Math.PI * 2);
    ctx.fill();
  }

  function buildPanels(data) {
    els.stage.innerHTML = "";
    state.panels = [];

    const b = data.building;
    const numFloors = b.max_floor - b.min_floor + 1;
    const floorH = Math.max(19, Math.min(28, Math.floor(470 / numFloors)));
    const shaftW = Math.max(44, Math.min(86, Math.floor(330 / b.elevators.length)));
    const badgeColW = 34;
    const pedColW = 46;
    const leftPad = badgeColW + pedColW;
    const topPad = 30;
    const bottomPad = 18;
    const canvasW = leftPad + b.elevators.length * shaftW + 16;
    const canvasH = topPad + numFloors * floorH + bottomPad;

    for (const run of data.runs) {
      const theme = ALGO_THEME[run.algorithm] || ALGO_THEME.smart;
      const card = document.createElement("article");
      card.className = `tower-card ${theme.cls}`;
      card.innerHTML = `
        <div class="tower-header">
          <span class="tower-pill">${theme.label}</span>
          <span class="tower-meta mono">${b.name}</span>
        </div>
        <div class="kpi-strip">
          <div title="Objective: DROPOFF - ASSIGN (lower is better)">
            <div class="kpi-main-label">Avg Total Time</div>
            <div class="kpi-main-value mono">${run.metrics.avg_total_s.toFixed(2)}s</div>
          </div>
          <div class="kpi-subs">
            <div>Wait<strong class="mono">${run.metrics.avg_wait_s.toFixed(1)}s</strong></div>
            <div>Travel<strong class="mono">${run.metrics.avg_travel_s.toFixed(1)}s</strong></div>
            <div>Done<strong class="mono js-completed">0/${data.num_requests}</strong></div>
            <div>Full<strong class="mono js-rereqs">0</strong></div>
          </div>
        </div>
        <div class="canvas-wrap">
          <canvas class="shaft-canvas" width="${canvasW}" height="${canvasH}"></canvas>
        </div>
        <details class="log-details">
          <summary>Event log (ASSIGN / PICKUP / DROPOFF)</summary>
          <div class="event-feed mono js-feed"></div>
        </details>
      `;

      els.stage.appendChild(card);
      const canvas = card.querySelector("canvas");
      const ctx = canvas.getContext("2d");

      state.panels.push({
        run,
        theme,
        canvas,
        ctx,
        floorH,
        shaftW,
        badgeColW,
        pedColW,
        leftPad,
        topPad,
        completedEl: card.querySelector(".js-completed"),
        rereqsEl: card.querySelector(".js-rereqs"),
        feedEl: card.querySelector(".js-feed"),
        servedSets: b.elevators.map((e) => new Set(e.floors)),
      });
    }

    if (data.runs.length >= 2) {
      const sorted = [...data.runs].sort((a, b2) => a.metrics.avg_total_s - b2.metrics.avg_total_s);
      const best = sorted[0];
      const worst = sorted[sorted.length - 1];
      const pct =
        worst.metrics.avg_total_s > 0
          ? ((worst.metrics.avg_total_s - best.metrics.avg_total_s) / worst.metrics.avg_total_s) * 100
          : 0;
      els.compareBanner.textContent = `🏆 Winner: ${best.algorithm.toUpperCase()} (${best.metrics.avg_total_s.toFixed(2)}s avg total) — ${pct.toFixed(1)}% faster than ${worst.algorithm.toUpperCase()} (${worst.metrics.avg_total_s.toFixed(2)}s)`;
      els.compareBanner.classList.remove("hidden");
    } else {
      els.compareBanner.classList.add("hidden");
    }
  }

  function drawPanel(panel, t) {
    const { run, theme, ctx, canvas, floorH, shaftW, badgeColW, leftPad, topPad, servedSets } = panel;
    const b = state.data.building;
    const frame = interpolateFrame(run.frames, t);
    if (!frame) return;

    panel.completedEl.textContent = `${frame.completed}/${state.data.num_requests}`;
    panel.rereqsEl.textContent = `${frame.rerequests}`;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const floorToY = (fl) => topPad + (b.max_floor - fl) * floorH;
    const buildingH = (b.max_floor - b.min_floor + 1) * floorH;

    // Subtle glowing glass facade backdrop behind shafts
    ctx.fillStyle = "rgba(30, 41, 59, 0.45)";
    ctx.fillRect(leftPad, topPad, b.elevators.length * shaftW, buildingH);
    ctx.strokeStyle = theme.glow;
    ctx.lineWidth = 1.5;
    ctx.strokeRect(leftPad, topPad, b.elevators.length * shaftW, buildingH);

    // 1. Floor badges, corridor lines, and waiting pedestrian silhouettes
    for (let fl = b.min_floor; fl <= b.max_floor; fl++) {
      const y = floorToY(fl);
      const isLobby = fl === b.lobby_floor;

      // Floor slab line
      ctx.strokeStyle = isLobby ? theme.accent : "rgba(148, 163, 184, 0.18)";
      ctx.lineWidth = isLobby ? 1.6 : 1;
      ctx.beginPath();
      ctx.moveTo(badgeColW + 2, y + floorH);
      ctx.lineTo(canvas.width - 10, y + floorH);
      ctx.stroke();

      // Color-coded floor badge (inspired by reference towers!)
      const bx = 4;
      const by = y + 3;
      const bw = 24;
      const bh = floorH - 6;
      ctx.fillStyle = isLobby ? theme.accent : theme.badgeBg;
      ctx.beginPath();
      ctx.roundRect(bx, by, bw, bh, 4);
      ctx.fill();

      ctx.fillStyle = isLobby ? "#0b1120" : theme.badgeText;
      ctx.font = "bold 9.5px Consolas, monospace";
      ctx.textAlign = "center";
      ctx.fillText(isLobby ? `L${fl}` : `${fl}`, bx + bw / 2, y + floorH * 0.68);

      // Waiting pedestrians standing in warm-lit corridor outside the shafts
      const waitCount = frame.waiting[String(fl)] || 0;
      if (waitCount > 0) {
        ctx.fillStyle = "rgba(254, 243, 199, 0.08)";
        ctx.fillRect(badgeColW + 2, y + 1, leftPad - badgeColW - 4, floorH - 2);
        const shown = Math.min(waitCount, 4);
        const pH = Math.min(15, floorH - 4);
        for (let p = 0; p < shown; p++) {
          const jColor = PERSON_JACKETS[(fl * 3 + p + 100) % PERSON_JACKETS.length];
          drawPerson(ctx, badgeColW + 10 + p * 9, y + floorH - 1.5, pH, jColor, fl + p);
        }
        if (waitCount > 4) {
          ctx.fillStyle = "#fde68a";
          ctx.font = "bold 9px Consolas, monospace";
          ctx.textAlign = "left";
          ctx.fillText(`+${waitCount - 4}`, badgeColW + 42, y + floorH - 4);
        }
      }
    }

    // 2. Glass shafts & illuminated elevator cabs with passenger silhouettes inside
    b.elevators.forEach((spec, idx) => {
      const x0 = leftPad + idx * shaftW;
      const shaftInnerX = x0 + 6;
      const shaftInnerW = shaftW - 12;

      // Elevator ID header
      ctx.fillStyle = "#e2e8f0";
      ctx.font = "bold 11px Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(spec.id, x0 + shaftW / 2, 18);

      // Vertical shaft rail
      ctx.fillStyle = "rgba(15, 23, 42, 0.55)";
      ctx.fillRect(shaftInnerX, topPad, shaftInnerW, buildingH);
      ctx.strokeStyle = "rgba(255, 255, 255, 0.08)";
      ctx.lineWidth = 1;
      ctx.strokeRect(shaftInnerX, topPad, shaftInnerW, buildingH);

      // Shade unserved express floors
      const served = servedSets[idx];
      for (let fl = b.min_floor; fl <= b.max_floor; fl++) {
        if (!served.has(fl)) {
          const y = floorToY(fl);
          ctx.fillStyle = "rgba(9, 13, 22, 0.82)";
          ctx.fillRect(shaftInnerX + 1, y + 1, shaftInnerW - 2, floorH - 2);
        }
      }

      // Glowing glass elevator cab
      const ev = frame.elevators[idx];
      const carY = floorToY(ev.pos) + 2;
      const carH = floorH - 4;
      const carX = shaftInnerX + 3;
      const carW = shaftInnerW - 6;

      const isOpen =
        ev.phase === "BOARDING" ||
        ev.phase === "DOORS_OPENING" ||
        ev.phase === "DOORS_CLOSING";
      const isIdle = ev.phase === "IDLE";

      ctx.save();
      if (!isIdle) {
        ctx.shadowColor = theme.accent;
        ctx.shadowBlur = isOpen ? 14 : 9;
      }
      const grad = ctx.createLinearGradient(carX, carY, carX, carY + carH);
      if (isIdle) {
        grad.addColorStop(0, "#475569");
        grad.addColorStop(1, "#334155");
      } else {
        grad.addColorStop(0, theme.cabTop);
        grad.addColorStop(1, theme.cabBot);
      }
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.roundRect(carX, carY, carW, carH, 5);
      ctx.fill();
      ctx.restore();

      // Illuminated glass cab interior window
      ctx.fillStyle = isOpen ? "rgba(255, 255, 255, 0.28)" : "rgba(15, 23, 42, 0.42)";
      ctx.beginPath();
      ctx.roundRect(carX + 3, carY + 2, carW - 6, carH - 4, 3);
      ctx.fill();

      // Draw lively miniature passengers INSIDE the illuminated glass cab!
      if (ev.persons > 0) {
        const shownInside = Math.min(ev.persons, 4);
        const spacing = (carW - 14) / Math.max(1, shownInside);
        const pH = Math.min(13, carH - 4);
        for (let p = 0; p < shownInside; p++) {
          const px = carX + 7 + spacing * (p + 0.5);
          const jColor = PERSON_JACKETS[(idx * 2 + p) % PERSON_JACKETS.length];
          drawPerson(ctx, px, carY + carH - 2, pH, jColor, idx + p);
        }
      }

      // Compact count + direction tag on cab
      const arrow = ev.dir > 0 ? "▲" : ev.dir < 0 ? "▼" : "";
      if (ev.persons > 4 || arrow) {
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 9px Consolas, monospace";
        ctx.textAlign = "right";
        ctx.fillText(`${arrow}${ev.persons}`, carX + carW - 3, carY + 9);
      }
    });

    // Event feed
    const recent = [];
    for (let i = run.events.length - 1; i >= 0 && recent.length < 6; i--) {
      if (run.events[i].time_s <= t + 1e-6) recent.push(run.events[i]);
    }
    panel.feedEl.innerHTML = recent.length
      ? recent
          .map(
            (e) =>
              `<div class="event-row">
                <span class="ev-${e.event}">${e.event}</span>
                <span>${e.request_id} (${e.src}→${e.dst}) · ${e.elevator_id}</span>
                <span>${e.time_s.toFixed(1)}s</span>
              </div>`
          )
          .join("")
      : `<div class="event-row"><span>Waiting for first event…</span></div>`;
  }

  function renderAll() {
    if (!state.data) return;
    els.slider.value = state.simTime.toFixed(1);
    els.clockDisplay.textContent = `${state.simTime.toFixed(1)}s / ${state.maxDuration.toFixed(1)}s`;
    for (const panel of state.panels) drawPanel(panel, state.simTime);
  }

  function tick(ts) {
    if (!state.playing) return;
    if (state.lastRafTs === null) state.lastRafTs = ts;
    const dtSec = Math.min(0.1, (ts - state.lastRafTs) / 1000);
    state.lastRafTs = ts;

    if (state.speed === 0) {
      state.simTime = state.maxDuration;
      state.playing = false;
      els.btnPlay.textContent = "Play";
    } else {
      state.simTime += dtSec * state.speed;
      if (state.simTime >= state.maxDuration) {
        state.simTime = state.maxDuration;
        state.playing = false;
        els.btnPlay.textContent = "Play";
      }
    }

    renderAll();
    if (state.playing) requestAnimationFrame(tick);
  }

  function startPlayback() {
    if (!state.data) return;
    if (state.simTime >= state.maxDuration) state.simTime = 0;
    state.playing = true;
    state.lastRafTs = null;
    els.btnPlay.textContent = "Pause";
    requestAnimationFrame(tick);
  }

  function pausePlayback() {
    state.playing = false;
    els.btnPlay.textContent = "Play";
  }

  async function runSimulation() {
    showError("");
    pausePlayback();
    showSimulation();
    els.btnRun.disabled = true;
    els.btnRun.textContent = "Running…";

    const tod = TOD_PRESETS[els.todSelect.value] || TOD_PRESETS.morning;
    const rawElev = els.numElevators.value.trim();
    const payload = {
      config: els.cfgSelect.value,
      pattern: tod.pattern,
      num_requests: Number(els.numRequests.value),
      duration_s: Number(els.durationS.value),
      seed: Number(els.seedInput.value),
      num_elevators: rawElev ? Number(rawElev) : null,
      algos: selectedAlgos(),
      esp32_url: els.esp32Url.value.trim(),
    };

    try {
      const res = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        showError(data.error || `HTTP ${res.status}`);
        return;
      }

      state.data = data;
      state.maxDuration = Math.max(...data.runs.map((r) => r.duration_s), 0.1);
      state.simTime = state.speed === 0 ? state.maxDuration : 0;

      els.playbackBar.classList.remove("hidden");
      els.slider.max = state.maxDuration.toFixed(1);
      els.slider.disabled = false;
      els.btnPlay.disabled = false;
      els.btnReset.disabled = false;
      els.btnExportCsv.disabled = false;

      buildPanels(data);
      renderAll();
      if (state.speed !== 0) startPlayback();
    } catch (err) {
      showError(`Request failed: ${err}`);
    } finally {
      els.btnRun.disabled = false;
      els.btnRun.textContent = "▶ Run Race";
    }
  }

  function exportCsv() {
    if (!state.data || !state.data.runs.length) return;
    const run = state.data.runs[state.data.runs.length - 1];
    const header = "request_id,time_s,src,dst,elevator_id,event,floor";
    const rows = run.events.map(
      (e) =>
        `${e.request_id},${Number(e.time_s).toFixed(2)},${e.src},${e.dst},${e.elevator_id},${e.event},${e.floor}`
    );
    const csv = [header, ...rows].join("\n") + "\n";
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `output_${run.algorithm}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  // Navigation
  els.navOverview.addEventListener("click", showOverview);
  els.navSimulation.addEventListener("click", showSimulation);

  // Hero launch buttons
  els.btnLaunchRace.addEventListener("click", () => {
    els.cfgSelect.value = "tower.config.json";
    els.todSelect.value = "morning";
    applyTimeOfDayTheme();
    els.loadSelect.value = "100";
    els.numRequests.value = "100";
    els.modeSelect.value = "race3";
    runSimulation();
  });

  els.btnLaunchEsp32.addEventListener("click", () => {
    els.cfgSelect.value = "example.config.json";
    els.todSelect.value = "morning";
    applyTimeOfDayTheme();
    els.loadSelect.value = "50";
    els.numRequests.value = "50";
    els.modeSelect.value = "esp32_vs_nearest";
    runSimulation();
  });

  els.btnLaunchCustom.addEventListener("click", () => {
    showSimulation();
    els.advDrawer.classList.remove("hidden");
  });

  // Sync load & time-of-day selectors with both simulator and living city scene
  els.todSelect.addEventListener("change", applyTimeOfDayTheme);
  els.loadSelect.addEventListener("change", () => {
    els.numRequests.value = els.loadSelect.value;
    if (window.CityScene) {
      window.CityScene.setLoad(els.loadSelect.value);
    }
  });

  // Controls
  els.btnRun.addEventListener("click", runSimulation);
  els.btnEspHealth.addEventListener("click", checkEsp32Health);
  els.btnExportCsv.addEventListener("click", exportCsv);
  els.btnToggleAdv.addEventListener("click", () => els.advDrawer.classList.toggle("hidden"));

  els.btnGuide.addEventListener("click", () => els.guideModal.classList.remove("hidden"));
  els.btnCloseGuide.addEventListener("click", () => els.guideModal.classList.add("hidden"));
  els.guideModal.addEventListener("click", (e) => {
    if (e.target === els.guideModal) els.guideModal.classList.add("hidden");
  });

  els.btnPlay.addEventListener("click", () => {
    if (state.playing) pausePlayback();
    else startPlayback();
  });

  els.btnReset.addEventListener("click", () => {
    pausePlayback();
    state.simTime = 0;
    renderAll();
  });

  els.slider.addEventListener("input", () => {
    pausePlayback();
    state.simTime = Number(els.slider.value);
    renderAll();
  });

  document.querySelectorAll(".btn-speed").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".btn-speed").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.speed = Number(btn.dataset.speed);
      if (state.speed === 0 && state.data) {
        pausePlayback();
        state.simTime = state.maxDuration;
        renderAll();
      }
    });
  });

  loadMeta();
})();
