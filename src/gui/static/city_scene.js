// Living animated city street backdrop (sky, sun/moon, skyline, trees, streetlamps,
// moving cars/buses, and walking pedestrians) reactive to Time of Day and Traffic Load.
(() => {
  const canvas = document.getElementById("city-bg-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  const PALETTES = {
    morning: {
      sky: ["#2b4570", "#5b7db1", "#d98b6c", "#f6c98e"],
      sunColor: "#fff3c4",
      sunY: 0.36,
      sunX: 0.78,
      isNight: false,
      lampsOn: false,
      farCity: "#435776",
      midCity: "#2f405c",
      windowLit: "rgba(255, 232, 170, 0.55)",
      treeCrown: "#2d6a4f",
      treeHighlight: "#52b788",
      road: "#2b303a",
      sidewalk: "#6c757d",
    },
    midday: {
      sky: ["#1e6091", "#348aa7", "#76c7e4", "#cfeef8"],
      sunColor: "#fffbeb",
      sunY: 0.18,
      sunX: 0.68,
      isNight: false,
      lampsOn: false,
      farCity: "#5c7d99",
      midCity: "#3d5a73",
      windowLit: "rgba(224, 242, 254, 0.45)",
      treeCrown: "#2b7a4b",
      treeHighlight: "#4ade80",
      road: "#333942",
      sidewalk: "#8b95a1",
    },
    evening: {
      sky: ["#1a1438", "#472556", "#a8445c", "#f28f52"],
      sunColor: "#ffd166",
      sunY: 0.44,
      sunX: 0.82,
      isNight: false,
      lampsOn: true,
      farCity: "#342748",
      midCity: "#221a35",
      windowLit: "rgba(255, 209, 102, 0.82)",
      treeCrown: "#1e463a",
      treeHighlight: "#2f6f58",
      road: "#1f232c",
      sidewalk: "#4a4e5c",
    },
    night: {
      sky: ["#050814", "#0c1428", "#16213e", "#1e2a4a"],
      sunColor: "#e2e8f0",
      sunY: 0.2,
      sunX: 0.8,
      isNight: true,
      lampsOn: true,
      farCity: "#131c31",
      midCity: "#0b1120",
      windowLit: "rgba(253, 224, 71, 0.85)",
      treeCrown: "#112b24",
      treeHighlight: "#1b4332",
      road: "#131720",
      sidewalk: "#2b303c",
    },
  };

  const JACKET_COLORS = ["#f97316", "#38bdf8", "#a855f7", "#10b981", "#f43f5e", "#eab308", "#e2e8f0"];
  const CAR_COLORS = ["#e2e8f0", "#ef4444", "#3b82f6", "#f59e0b", "#14b8a6", "#94a3b8"];

  let width = 0;
  let height = 0;
  let tod = "morning";
  let loadLevel = 100;

  let stars = [];
  let clouds = [];
  let farBuildings = [];
  let midBuildings = [];
  let trees = [];
  let cars = [];
  let walkers = [];

  function seededRand(seed) {
    let s = seed % 2147483647;
    if (s <= 0) s += 2147483646;
    return () => {
      s = (s * 16807) % 2147483647;
      return (s - 1) / 2147483646;
    };
  }

  function rebuildScene() {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
    const rng = seededRand(1337);

    stars = Array.from({ length: 70 }, () => ({
      x: rng() * width,
      y: rng() * height * 0.55,
      r: 0.7 + rng() * 1.4,
      phase: rng() * Math.PI * 2,
    }));

    clouds = Array.from({ length: 6 }, () => ({
      x: rng() * width,
      y: height * (0.1 + rng() * 0.25),
      w: 90 + rng() * 110,
      speed: 4 + rng() * 7,
    }));

    farBuildings = [];
    for (let x = -20; x < width + 60; ) {
      const w = 44 + rng() * 64;
      const h = height * (0.18 + rng() * 0.26);
      farBuildings.push({ x, w, h });
      x += w + 4 + rng() * 12;
    }

    midBuildings = [];
    for (let x = -10; x < width + 80; ) {
      const w = 54 + rng() * 78;
      const h = height * (0.12 + rng() * 0.2);
      const cols = Math.max(2, Math.floor(w / 14));
      const rows = Math.max(3, Math.floor(h / 18));
      const litMask = Array.from({ length: cols * rows }, () => rng() > 0.45);
      midBuildings.push({ x, w, h, cols, rows, litMask });
      x += w + 8 + rng() * 18;
    }

    trees = [];
    const treeStep = Math.max(120, Math.floor(width / 10));
    for (let x = 40; x < width; x += treeStep) {
      trees.push({
        x: x + (rng() - 0.5) * 30,
        scale: 0.85 + rng() * 0.35,
      });
    }

    syncTrafficDensity();
  }

  function syncTrafficDensity() {
    const densityFactor = Math.max(0.5, Math.min(2.4, loadLevel / 100));
    const targetCars = Math.round(5 * densityFactor);
    const targetWalkers = Math.round(18 * densityFactor);

    while (cars.length < targetCars) {
      const dir = cars.length % 2 === 0 ? 1 : -1;
      const isBus = cars.length % 5 === 0;
      cars.push({
        x: Math.random() * (width || 1200),
        dir,
        isBus,
        speed: (isBus ? 42 : 65 + Math.random() * 45) * dir,
        color: isBus ? "#f8fafc" : CAR_COLORS[cars.length % CAR_COLORS.length],
        laneOffset: dir > 0 ? 0 : 18,
      });
    }
    cars.length = targetCars;

    while (walkers.length < targetWalkers) {
      const dir = Math.random() > 0.5 ? 1 : -1;
      walkers.push({
        x: Math.random() * (width || 1200),
        dir,
        speed: (14 + Math.random() * 16) * dir,
        phase: Math.random() * Math.PI * 2,
        jacket: JACKET_COLORS[walkers.length % JACKET_COLORS.length],
        scale: 0.88 + Math.random() * 0.24,
        yJitter: (Math.random() - 0.5) * 8,
      });
    }
    walkers.length = targetWalkers;
  }

  function drawSky(pal, tSec) {
    const grad = ctx.createLinearGradient(0, 0, 0, height * 0.84);
    grad.addColorStop(0, pal.sky[0]);
    grad.addColorStop(0.42, pal.sky[1]);
    grad.addColorStop(0.76, pal.sky[2]);
    grad.addColorStop(1, pal.sky[3]);
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, width, height);

    if (pal.isNight) {
      for (const s of stars) {
        const alpha = 0.45 + 0.55 * Math.sin(tSec * 1.5 + s.phase);
        ctx.fillStyle = `rgba(248, 250, 252, ${alpha.toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Sun or Moon with soft atmospheric glow
    const sx = width * pal.sunX;
    const sy = height * pal.sunY;
    const glow = ctx.createRadialGradient(sx, sy, 6, sx, sy, pal.isNight ? 70 : 160);
    glow.addColorStop(0, pal.sunColor);
    glow.addColorStop(0.25, pal.isNight ? "rgba(226,232,240,0.35)" : "rgba(255,235,175,0.45)");
    glow.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(sx, sy, pal.isNight ? 70 : 160, 0, Math.PI * 2);
    ctx.fill();

    // Soft drifting clouds in daytime/sunset
    if (!pal.isNight) {
      ctx.fillStyle = tod === "evening" ? "rgba(254, 215, 170, 0.16)" : "rgba(255, 255, 255, 0.18)";
      for (const c of clouds) {
        ctx.beginPath();
        ctx.ellipse(c.x, c.y, c.w * 0.5, 16, 0, 0, Math.PI * 2);
        ctx.ellipse(c.x - c.w * 0.22, c.y + 5, c.w * 0.3, 12, 0, 0, Math.PI * 2);
        ctx.ellipse(c.x + c.w * 0.24, c.y + 6, c.w * 0.28, 11, 0, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  function drawCity(pal, groundY) {
    // Distant skyline
    ctx.fillStyle = pal.farCity;
    for (const b of farBuildings) {
      ctx.fillRect(b.x, groundY - b.h, b.w, b.h);
    }

    // Mid-ground buildings with lit windows
    for (const b of midBuildings) {
      const top = groundY - b.h;
      ctx.fillStyle = pal.midCity;
      ctx.fillRect(b.x, top, b.w, b.h);

      const cw = (b.w - 10) / b.cols;
      const rh = (b.h - 14) / b.rows;
      ctx.fillStyle = pal.windowLit;
      for (let r = 0; r < b.rows; r++) {
        for (let c = 0; c < b.cols; c++) {
          if (b.litMask[r * b.cols + c]) {
            ctx.fillRect(b.x + 6 + c * cw, top + 8 + r * rh, Math.max(3, cw - 5), Math.max(4, rh - 6));
          }
        }
      }
    }
  }

  function drawStreet(pal, groundY) {
    const sidewalkH = 26;
    const roadY = groundY + sidewalkH;
    const roadH = height - roadY;

    // Sidewalk
    ctx.fillStyle = pal.sidewalk;
    ctx.fillRect(0, groundY, width, sidewalkH);
    ctx.fillStyle = "rgba(255,255,255,0.12)";
    ctx.fillRect(0, groundY, width, 2);

    // Road asphalt
    ctx.fillStyle = pal.road;
    ctx.fillRect(0, roadY, width, roadH);

    // Dashed lane divider
    ctx.strokeStyle = "rgba(250, 204, 21, 0.55)";
    ctx.lineWidth = 2;
    ctx.setLineDash([18, 16]);
    ctx.beginPath();
    ctx.moveTo(0, roadY + Math.min(26, roadH * 0.48));
    ctx.lineTo(width, roadY + Math.min(26, roadH * 0.48));
    ctx.stroke();
    ctx.setLineDash([]);

    // Trees & streetlamps along the sidewalk
    for (let i = 0; i < trees.length; i++) {
      const tr = trees[i];
      const s = tr.scale;
      // Trunk
      ctx.fillStyle = "#4a3525";
      ctx.fillRect(tr.x - 3 * s, groundY - 22 * s, 6 * s, 26 * s);
      // Foliage
      ctx.fillStyle = pal.treeCrown;
      ctx.beginPath();
      ctx.arc(tr.x, groundY - 28 * s, 16 * s, 0, Math.PI * 2);
      ctx.arc(tr.x - 10 * s, groundY - 22 * s, 11 * s, 0, Math.PI * 2);
      ctx.arc(tr.x + 10 * s, groundY - 22 * s, 11 * s, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = pal.treeHighlight;
      ctx.beginPath();
      ctx.arc(tr.x - 4 * s, groundY - 32 * s, 7 * s, 0, Math.PI * 2);
      ctx.fill();

      // Streetlamp every other tree
      if (i % 2 === 0) {
        const lx = tr.x + 56;
        ctx.strokeStyle = "#475569";
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(lx, groundY + 4);
        ctx.lineTo(lx, groundY - 46);
        ctx.lineTo(lx + 10, groundY - 46);
        ctx.stroke();

        if (pal.lampsOn) {
          const cone = ctx.createRadialGradient(lx + 10, groundY - 44, 2, lx + 10, groundY - 10, 48);
          cone.addColorStop(0, "rgba(254, 240, 138, 0.75)");
          cone.addColorStop(1, "rgba(254, 240, 138, 0)");
          ctx.fillStyle = cone;
          ctx.beginPath();
          ctx.arc(lx + 10, groundY - 24, 48, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }

    return roadY;
  }

  function drawWalkers(groundY, tSec) {
    for (const w of walkers) {
      const footY = groundY + 18 + w.yJitter;
      const s = w.scale;
      const stride = Math.sin(tSec * 7 + w.phase) * 3.5 * s;

      // Ground shadow
      ctx.fillStyle = "rgba(0, 0, 0, 0.28)";
      ctx.beginPath();
      ctx.ellipse(w.x, footY + 1, 5 * s, 2 * s, 0, 0, Math.PI * 2);
      ctx.fill();

      // Animated legs
      ctx.strokeStyle = "#1e293b";
      ctx.lineWidth = 2 * s;
      ctx.beginPath();
      ctx.moveTo(w.x, footY - 8 * s);
      ctx.lineTo(w.x + stride, footY);
      ctx.moveTo(w.x, footY - 8 * s);
      ctx.lineTo(w.x - stride, footY);
      ctx.stroke();

      // Colorful jacket torso
      ctx.fillStyle = w.jacket;
      ctx.beginPath();
      ctx.roundRect(w.x - 3.2 * s, footY - 17 * s, 6.4 * s, 9.5 * s, 2.5);
      ctx.fill();

      // Head
      ctx.fillStyle = "#fde2c4";
      ctx.beginPath();
      ctx.arc(w.x, footY - 20.5 * s, 2.9 * s, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function drawCars(pal, roadY) {
    for (const c of cars) {
      const y = roadY + 10 + c.laneOffset;
      const w = c.isBus ? 68 : 34;
      const h = c.isBus ? 20 : 12;

      // Headlight beam at evening/night
      if (pal.lampsOn) {
        const beamX = c.dir > 0 ? c.x + w : c.x;
        const grad = ctx.createLinearGradient(beamX, y, beamX + 46 * c.dir, y);
        grad.addColorStop(0, "rgba(254, 249, 195, 0.45)");
        grad.addColorStop(1, "rgba(254, 249, 195, 0)");
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.moveTo(beamX, y + h - 4);
        ctx.lineTo(beamX + 46 * c.dir, y + h - 10);
        ctx.lineTo(beamX + 46 * c.dir, y + h + 4);
        ctx.closePath();
        ctx.fill();
      }

      // Car/Bus body
      ctx.fillStyle = c.color;
      ctx.beginPath();
      ctx.roundRect(c.x, y, w, h, 4);
      ctx.fill();

      // Windows
      ctx.fillStyle = "rgba(15, 23, 42, 0.72)";
      if (c.isBus) {
        for (let i = 0; i < 4; i++) {
          ctx.fillRect(c.x + 6 + i * 14, y + 4, 10, 7);
        }
      } else {
        ctx.fillRect(c.x + 7, y + 2, w - 14, 5);
      }

      // Wheels
      ctx.fillStyle = "#090d16";
      ctx.beginPath();
      ctx.arc(c.x + 8, y + h, 3.2, 0, Math.PI * 2);
      ctx.arc(c.x + w - 8, y + h, 3.2, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  let lastTs = 0;
  function frame(ts) {
    const dt = lastTs ? Math.min(0.05, (ts - lastTs) / 1000) : 0.016;
    lastTs = ts;
    const tSec = ts / 1000;
    const pal = PALETTES[tod] || PALETTES.morning;

    // Update clouds, cars, walkers
    for (const c of clouds) {
      c.x += c.speed * dt;
      if (c.x - c.w > width) c.x = -c.w;
    }
    for (const car of cars) {
      car.x += car.speed * dt;
      if (car.dir > 0 && car.x > width + 80) car.x = -80;
      if (car.dir < 0 && car.x < -90) car.x = width + 80;
    }
    for (const w of walkers) {
      w.x += w.speed * dt;
      if (w.dir > 0 && w.x > width + 20) w.x = -20;
      if (w.dir < 0 && w.x < -20) w.x = width + 20;
    }

    const groundY = height - 92;
    drawSky(pal, tSec);
    drawCity(pal, groundY);
    const roadY = drawStreet(pal, groundY);
    drawWalkers(groundY, tSec);
    drawCars(pal, roadY);

    requestAnimationFrame(frame);
  }

  window.CityScene = {
    setTimeOfDay(nextTod) {
      if (PALETTES[nextTod]) tod = nextTod;
    },
    setLoad(nextLoad) {
      loadLevel = Number(nextLoad) || 100;
      syncTrafficDensity();
    },
  };

  window.addEventListener("resize", rebuildScene);
  rebuildScene();
  requestAnimationFrame(frame);
})();
