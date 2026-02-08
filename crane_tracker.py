#!/usr/bin/env python3
"""Senbazuru — Track your journey to 1000 paper cranes."""

import json
import os
import signal
import sys
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler

SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cranes.json")
PORT = 8742
GOAL = 1000
PALETTE = ["#043635", "#AFD4BD", "#DCE9DC", "#FFEFE1", "#F9CCA6", "#E69680"]


def load_cranes():
    """Load cranes as {color: count} dict. Migrates old formats."""
    if os.path.exists(SAVE_FILE):
        with open(SAVE_FILE, "r") as f:
            data = json.load(f)
            # New format: {"cranes": {"#FFEFE1": 43, ...}}
            if "cranes" in data and isinstance(data["cranes"], dict):
                return data["cranes"]
            # Old array format: {"cranes": ["#FFEFE1", "#FFEFE1", ...]}
            if "cranes" in data and isinstance(data["cranes"], list):
                counts = {}
                for c in data["cranes"]:
                    counts[c] = counts.get(c, 0) + 1
                return counts
            # Oldest format: {"count": 43}
            if "count" in data:
                count = data["count"]
                if count > 0:
                    # assign all to first palette color as a guess
                    return {PALETTE[3]: count}  # default to Cream
                return {}
    return {}


def save_cranes(cranes):
    with open(SAVE_FILE, "w") as f:
        json.dump({"cranes": cranes}, f)


HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Senbazuru — 1000 Cranes</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;800&family=Noto+Sans+JP:wght@300;500&display=swap');

  * { margin: 0; padding: 0; box-sizing: border-box; }

  :root {
    --bg: #0f0f1a;
    --bg2: #1a1a2e;
    --accent: #e94560;
    --accent-glow: #ff6b81;
    --text: #eaeaea;
    --dim: #6a6a7a;
    --gold: #f5c842;
    --bar-bg: #1e1e3a;
    --green: #4ecca3;
  }

  html { height: 100%; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'Inter', -apple-system, sans-serif;
    min-height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    user-select: none;
  }

  /* ---- Startup ---- */
  .startup-overlay {
    position: fixed; inset: 0; background: var(--bg);
    display: flex; justify-content: center; align-items: center;
    z-index: 100; transition: opacity 0.4s ease, visibility 0.4s ease;
  }
  .startup-overlay.hidden { opacity: 0; visibility: hidden; pointer-events: none; }
  .startup-box { text-align: center; width: 380px; }
  .startup-box .kanji { font-family: 'Noto Sans JP', serif; font-size: 2.2rem; color: var(--text); margin-bottom: 4px; }
  .startup-box .subtitle { font-size: 0.8rem; color: var(--dim); letter-spacing: 5px; text-transform: uppercase; margin-bottom: 20px; }
  .startup-box .saved-msg { color: var(--accent-glow); font-size: 0.9rem; margin-bottom: 16px; }

  .startup-colors-grid {
    display: flex; flex-direction: column; gap: 8px;
    margin: 0 auto 16px; width: 280px;
  }
  .startup-color-row {
    display: flex; align-items: center; gap: 10px;
  }
  .startup-color-dot {
    width: 24px; height: 24px; border-radius: 50%; flex-shrink: 0;
  }
  .startup-color-name {
    font-size: 0.8rem; color: var(--dim); width: 52px; text-align: left;
  }
  .startup-color-input {
    width: 72px; padding: 6px 8px; font-size: 1rem; text-align: center;
    background: var(--bg2); border: 2px solid #2a2a4a; border-radius: 8px;
    color: var(--text); outline: none; font-family: 'Inter', sans-serif;
    -moz-appearance: textfield;
  }
  .startup-color-input::-webkit-inner-spin-button,
  .startup-color-input::-webkit-outer-spin-button { -webkit-appearance: none; }
  .startup-color-input:focus { border-color: var(--accent); }
  .startup-total {
    font-size: 0.85rem; color: var(--dim); margin-bottom: 4px;
  }
  .startup-total b { color: var(--text); }

  .start-btn {
    display: inline-block; margin-top: 12px; padding: 12px 36px;
    background: var(--accent); color: white; font-size: 1rem; font-weight: 600;
    border: none; border-radius: 12px; cursor: pointer;
    transition: transform 0.15s, background 0.2s;
  }
  .start-btn:hover { background: var(--accent-glow); transform: scale(1.04); }
  .start-btn:active { transform: scale(0.97); }

  /* ---- Main app ---- */
  .app {
    text-align: center; width: 100%; max-width: 600px;
    padding: 0 20px; transition: opacity 0.4s;
  }
  .header { padding-top: 24px; }
  .header .kanji { font-family: 'Noto Sans JP', serif; font-size: 1.1rem; color: var(--dim); }
  .header .label { font-size: 0.6rem; color: var(--dim); letter-spacing: 5px; text-transform: uppercase; margin-bottom: 8px; }

  .counter-area {
    position: relative; height: 140px;
    display: flex; flex-direction: column; justify-content: center; align-items: center;
  }
  .count {
    font-size: 5.5rem; font-weight: 800; line-height: 1;
    transition: color 0.15s; position: relative; z-index: 2;
  }
  .count.flash { color: var(--accent-glow); }
  .count.complete { color: var(--gold); }
  .remaining { font-size: 0.85rem; color: var(--dim); margin-top: 2px; }
  .remaining.complete { color: var(--gold); font-weight: 600; }

  .message {
    height: 28px; font-size: 0.9rem; color: var(--accent-glow);
    font-style: italic; margin: 4px 0 10px;
  }
  .message.milestone { color: var(--gold); font-style: normal; font-weight: 600; font-size: 1rem; }

  .bar-container { padding: 0 20px; margin-bottom: 4px; }
  .bar-track {
    width: 100%; height: 18px; background: var(--bar-bg);
    border-radius: 9px; overflow: hidden; position: relative;
  }
  .bar-fill {
    height: 100%; width: 0%;
    background: linear-gradient(90deg, var(--accent), var(--accent-glow));
    border-radius: 9px; transition: width 0.4s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .bar-fill.complete { background: linear-gradient(90deg, var(--green), #6fe8c0); }
  .pct { font-size: 0.75rem; color: var(--dim); font-weight: 600; margin-bottom: 12px; }

  /* ---- Color picker ---- */
  .color-picker { display: flex; gap: 6px; justify-content: center; align-items: center; margin-bottom: 12px; }
  .swatch {
    width: 40px; height: 40px; border-radius: 50%; border: 3px solid transparent;
    cursor: pointer; transition: transform 0.15s, border-color 0.2s, box-shadow 0.2s;
    position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center;
  }
  .swatch:hover { transform: scale(1.12); }
  .swatch.active {
    border-color: var(--text);
    box-shadow: 0 0 12px rgba(255,255,255,0.25);
  }
  .swatch-check {
    position: absolute; top: -2px; left: -2px; right: -2px; bottom: -2px;
    display: flex; align-items: center; justify-content: center;
    font-size: 14px; font-weight: 800; opacity: 0; transition: opacity 0.15s;
  }
  .swatch.active .swatch-check { opacity: 1; }
  .swatch-count {
    position: absolute; bottom: -14px; font-size: 0.55rem; font-weight: 600;
    color: var(--dim); white-space: nowrap;
  }

  /* ---- Buttons ---- */
  .controls { display: flex; gap: 12px; justify-content: center; align-items: center; margin: 14px 0 12px; }
  .btn-minus, .btn-plus {
    border: none; cursor: pointer; border-radius: 16px;
    font-family: 'Inter', sans-serif; transition: transform 0.12s, background 0.2s;
  }
  .btn-minus:active, .btn-plus:active { transform: scale(0.92); }
  .btn-minus {
    width: 48px; height: 48px; font-size: 1.4rem; font-weight: 600;
    background: var(--bg2); color: var(--dim);
  }
  .btn-minus:hover { background: #252545; color: var(--text); }
  .btn-plus {
    width: 80px; height: 80px; font-size: 2.4rem; font-weight: 300;
    background: var(--accent); color: white;
    box-shadow: 0 4px 20px rgba(233, 69, 96, 0.35);
    border-radius: 50%;
  }
  .btn-plus:hover { background: var(--accent-glow); transform: scale(1.06); }
  .btn-plus:active { transform: scale(0.93) !important; }
  .btn-plus.pop { animation: pop 0.2s ease; }
  @keyframes pop { 0%{transform:scale(1)} 50%{transform:scale(1.14)} 100%{transform:scale(1)} }

  .hint { font-size: 0.7rem; color: var(--dim); margin-bottom: 16px; }

  /* ---- Crane gallery ---- */
  .flock-section { width: 100%; max-width: 560px; margin: 0 auto; padding-bottom: 40px; }
  .flock-label {
    font-size: 0.65rem; color: var(--dim); letter-spacing: 3px;
    text-transform: uppercase; margin-bottom: 10px; text-align: center;
  }
  .color-group { margin-bottom: 14px; }
  .color-group-header {
    display: flex; align-items: center; gap: 8px; margin-bottom: 6px; padding-left: 4px;
  }
  .color-group-dot { width: 10px; height: 10px; border-radius: 50%; }
  .color-group-label { font-size: 0.7rem; color: var(--dim); }
  .color-group-count { font-size: 0.7rem; color: var(--dim); font-weight: 600; }
  .flock-row {
    display: flex; flex-wrap: wrap; gap: 3px;
  }
  .crane-icon {
    width: 28px; height: 28px;
    transition: transform 0.2s;
  }
  .crane-icon:hover { transform: scale(1.3) rotate(-5deg); }
  .crane-icon.new {
    animation: crane-in 0.35s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
  }
  @keyframes crane-in {
    0%   { transform: scale(0) rotate(-30deg); opacity: 0; }
    100% { transform: scale(1) rotate(0deg); opacity: 1; }
  }

  /* ---- Particles ---- */
  .particle {
    position: fixed; border-radius: 50%; pointer-events: none; z-index: 10;
  }
  .confetti-piece {
    position: fixed; width: 10px; height: 20px; border-radius: 2px;
    z-index: 200; animation: confetti-fall linear forwards;
  }
  @keyframes confetti-fall {
    0%   { transform: translateY(-20px) rotate(0deg); opacity: 1; }
    100% { transform: translateY(110vh) rotate(720deg); opacity: 0; }
  }
</style>
</head>
<body>

<!-- Startup -->
<div class="startup-overlay" id="startup">
  <div class="startup-box">
    <div class="kanji">千羽鶴</div>
    <div class="subtitle">Senbazuru</div>
    <div class="saved-msg" id="savedMsg"></div>
    <div style="font-size:0.8rem;color:#6a6a7a;margin-bottom:12px;">Cranes folded per color</div>
    <div class="startup-colors-grid" id="startupGrid"></div>
    <div class="startup-total" id="startupTotal">Total: <b>0</b> / 1000</div>
    <button class="start-btn" id="startBtn">Start Folding</button>
  </div>
</div>

<!-- Main app -->
<div class="app" id="app" style="opacity:0;">
  <div class="header">
    <div class="kanji">千羽鶴</div>
    <div class="label">Senbazuru</div>
  </div>

  <div class="counter-area" id="counterArea">
    <div class="count" id="count">0</div>
    <div class="remaining" id="remaining">of 1000 cranes · 1000 remaining</div>
  </div>

  <div class="message" id="message">&nbsp;</div>

  <div class="bar-container">
    <div class="bar-track">
      <div class="bar-fill" id="barFill"></div>
    </div>
  </div>
  <div class="pct" id="pct">0.0%</div>

  <div class="color-picker" id="colorPicker"></div>

  <div class="controls">
    <button class="btn-minus" id="btnMinus">−</button>
    <button class="btn-plus" id="btnPlus">+</button>
  </div>

  <div class="hint">spacebar or click <b>+</b> to fold · <b>1-6</b> to pick color · <b>−</b> removes from selected color</div>

  <div class="flock-section" id="flockSection"></div>
</div>

<script>
const GOAL = 1000;
const PALETTE = ["#043635","#AFD4BD","#DCE9DC","#FFEFE1","#F9CCA6","#E69680"];
const PALETTE_NAMES = ["Forest","Sage","Mist","Cream","Peach","Coral"];

const MILESTONES = {
  1:"Your first crane! The journey begins.", 10:"10 cranes! Building momentum.",
  25:"25 down — a quarter of a hundred!", 50:"50 cranes! Halfway to 100.",
  100:"100 cranes! 10% of the way there.", 200:"200! One fifth complete.",
  250:"Quarter of the way to 1000!", 333:"A third of the way — keep going!",
  400:"400 cranes! You're in a rhythm.", 500:"HALFWAY! 500 cranes folded!",
  600:"600! More done than left to do.", 700:"700 — the home stretch begins.",
  750:"Three quarters done!", 800:"800! Only 200 to go.",
  900:"900! So close you can feel it.", 950:"950 — just 50 more!",
  975:"975! Almost there…", 990:"990! Single digits remain!",
  999:"999… one more crane…", 1000:"1000 CRANES! Your wish awaits."
};
const ENCOURAGEMENTS = [
  "Nice fold!","Another one!","Keep it up!","Steady hands.","Beautiful.",
  "One more down.","Folding on!","Smooth crease.","Paper magic.","Crane added!",
  "Well folded.","Progress!","On a roll!","Fold by fold.","Graceful."
];

function craneSVG(color, size) {
  const r = parseInt(color.slice(1,3),16), g = parseInt(color.slice(3,5),16), b = parseInt(color.slice(5,7),16);
  const lum = (0.299*r + 0.587*g + 0.114*b) / 255;
  const stroke = lum > 0.55 ? "rgba(0,0,0,0.18)" : "rgba(255,255,255,0.2)";
  const highlight = lum > 0.55 ? "rgba(255,255,255,0.5)" : "rgba(255,255,255,0.35)";
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="${size}" height="${size}">
    <polygon points="32,8 52,34 32,28 12,34" fill="${color}" stroke="${stroke}" stroke-width="1" stroke-linejoin="round"/>
    <polygon points="32,28 12,34 4,20" fill="${color}" stroke="${stroke}" stroke-width="1" stroke-linejoin="round"/>
    <polygon points="32,28 52,34 60,20" fill="${color}" stroke="${stroke}" stroke-width="1" stroke-linejoin="round"/>
    <polygon points="32,28 26,46 38,46" fill="${color}" stroke="${stroke}" stroke-width="1" stroke-linejoin="round"/>
    <line x1="32" y1="18" x2="20" y2="30" stroke="${highlight}" stroke-width="0.8"/>
    <line x1="32" y1="18" x2="44" y2="30" stroke="${highlight}" stroke-width="0.8"/>
    <polygon points="32,8 29,14 35,14" fill="${color}" stroke="${stroke}" stroke-width="0.5" stroke-linejoin="round"/>
  </svg>`;
}

// State: {color: count}
let cranes = {};
let selectedColor = 0;
let msgTimer = null;
let lastAddedColor = null; // track which color was just added for animation

function totalCranes() {
  return Object.values(cranes).reduce((a, b) => a + b, 0);
}

function getCount(color) {
  return cranes[color] || 0;
}

// DOM
const countEl = document.getElementById("count");
const remainingEl = document.getElementById("remaining");
const messageEl = document.getElementById("message");
const barFill = document.getElementById("barFill");
const pctEl = document.getElementById("pct");
const btnPlus = document.getElementById("btnPlus");
const btnMinus = document.getElementById("btnMinus");
const counterArea = document.getElementById("counterArea");
const appEl = document.getElementById("app");
const startupEl = document.getElementById("startup");
const startBtn = document.getElementById("startBtn");
const savedMsg = document.getElementById("savedMsg");
const colorPicker = document.getElementById("colorPicker");
const flockSection = document.getElementById("flockSection");
const startupGrid = document.getElementById("startupGrid");
const startupTotal = document.getElementById("startupTotal");

// ---- Startup grid ----
const startupInputs = [];
PALETTE.forEach((c, i) => {
  const row = document.createElement("div");
  row.className = "startup-color-row";

  const dot = document.createElement("div");
  dot.className = "startup-color-dot";
  dot.style.background = c;

  const name = document.createElement("div");
  name.className = "startup-color-name";
  name.textContent = PALETTE_NAMES[i];

  const input = document.createElement("input");
  input.type = "number";
  input.className = "startup-color-input";
  input.min = "0";
  input.max = "1000";
  input.value = "0";
  input.addEventListener("input", updateStartupTotal);

  startupInputs.push(input);
  row.appendChild(dot);
  row.appendChild(name);
  row.appendChild(input);
  startupGrid.appendChild(row);
});

function updateStartupTotal() {
  let total = 0;
  startupInputs.forEach(inp => { total += Math.max(0, parseInt(inp.value) || 0); });
  startupTotal.innerHTML = `Total: <b>${Math.min(total, GOAL)}</b> / ${GOAL}`;
}

// ---- Color picker (main app) ----
const swatchEls = [];
PALETTE.forEach((c, i) => {
  const sw = document.createElement("div");
  sw.className = "swatch" + (i === 0 ? " active" : "");
  sw.style.background = c;
  sw.title = PALETTE_NAMES[i] + " (press " + (i+1) + ")";

  const r = parseInt(c.slice(1,3),16), g = parseInt(c.slice(3,5),16), b = parseInt(c.slice(5,7),16);
  const checkColor = (0.299*r+0.587*g+0.114*b)/255 > 0.55 ? "#1a1a2e" : "#fff";

  const check = document.createElement("div");
  check.className = "swatch-check";
  check.style.color = checkColor;
  check.textContent = "✓";

  const cnt = document.createElement("div");
  cnt.className = "swatch-count";
  cnt.textContent = "0";

  sw.appendChild(check);
  sw.appendChild(cnt);
  sw.addEventListener("click", () => selectColor(i));
  colorPicker.appendChild(sw);
  swatchEls.push({ el: sw, countEl: cnt });
});

function selectColor(i) {
  selectedColor = i;
  swatchEls.forEach((s, idx) => s.el.classList.toggle("active", idx === i));
}

function updateSwatchCounts() {
  PALETTE.forEach((c, i) => {
    swatchEls[i].countEl.textContent = getCount(c);
  });
}

// ---- Server ----
async function serverSave() {
  try {
    await fetch("/save", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({cranes})
    });
  } catch(e) {}
}

// ---- Startup ----
async function init() {
  try {
    const resp = await fetch("/load");
    const data = await resp.json();
    cranes = data.cranes || {};
    // Fill startup inputs
    PALETTE.forEach((c, i) => {
      startupInputs[i].value = getCount(c);
    });
    const t = totalCranes();
    if (t > 0)
      savedMsg.textContent = "Welcome back! You have " + t + " cranes.";
    updateStartupTotal();
  } catch(e) {}
  startupInputs[0].focus();
  startupInputs[0].select();
}

function launchApp() {
  // Read values from startup inputs
  cranes = {};
  let total = 0;
  PALETTE.forEach((c, i) => {
    let v = Math.max(0, parseInt(startupInputs[i].value) || 0);
    if (total + v > GOAL) v = GOAL - total;
    if (v > 0) cranes[c] = v;
    total += v;
  });
  serverSave();
  startupEl.classList.add("hidden");
  appEl.style.opacity = "1";
  lastAddedColor = null;
  updateDisplay();
  updateSwatchCounts();
  renderFlock();
}

startBtn.addEventListener("click", launchApp);
// Enter on any startup input launches
startupInputs.forEach(inp => {
  inp.addEventListener("keydown", e => { if (e.key === "Enter") launchApp(); });
});

// ---- Display ----
function updateDisplay() {
  const c = Math.min(totalCranes(), GOAL);
  countEl.textContent = c;
  const rem = GOAL - c;
  if (c >= GOAL) {
    remainingEl.textContent = "COMPLETE!";
    remainingEl.className = "remaining complete";
    countEl.classList.add("complete");
  } else {
    remainingEl.textContent = "of " + GOAL + " cranes  ·  " + rem + " remaining";
    remainingEl.className = "remaining";
    countEl.classList.remove("complete");
  }
  const pct = (c / GOAL) * 100;
  barFill.style.width = pct + "%";
  barFill.classList.toggle("complete", c >= GOAL);
  pctEl.textContent = pct.toFixed(1) + "%";
}

function renderFlock() {
  flockSection.innerHTML = "";
  let anyShown = false;

  PALETTE.forEach((color, pi) => {
    const n = getCount(color);
    if (n <= 0) return;
    anyShown = true;

    const group = document.createElement("div");
    group.className = "color-group";

    const header = document.createElement("div");
    header.className = "color-group-header";

    const dot = document.createElement("div");
    dot.className = "color-group-dot";
    dot.style.background = color;

    const label = document.createElement("span");
    label.className = "color-group-label";
    label.textContent = PALETTE_NAMES[pi];

    const cnt = document.createElement("span");
    cnt.className = "color-group-count";
    cnt.textContent = "× " + n;

    header.appendChild(dot);
    header.appendChild(label);
    header.appendChild(cnt);
    group.appendChild(header);

    const row = document.createElement("div");
    row.className = "flock-row";

    for (let i = 0; i < n; i++) {
      const div = document.createElement("div");
      const isNew = lastAddedColor === color && i === n - 1;
      div.className = "crane-icon" + (isNew ? " new" : "");
      div.innerHTML = craneSVG(color, 28);
      row.appendChild(div);
    }

    group.appendChild(row);
    flockSection.appendChild(group);
  });

  if (anyShown) {
    const lbl = document.createElement("div");
    lbl.className = "flock-label";
    lbl.textContent = "Your flock";
    flockSection.insertBefore(lbl, flockSection.firstChild);
  }
}

function showMessage(text, duration, isMilestone) {
  if (msgTimer) clearTimeout(msgTimer);
  messageEl.textContent = text;
  messageEl.className = "message" + (isMilestone ? " milestone" : "");
  msgTimer = setTimeout(() => { messageEl.innerHTML = "&nbsp;"; }, duration);
}

// ---- Add / Remove ----
function addCrane() {
  if (!startupEl.classList.contains("hidden")) return;
  if (totalCranes() >= GOAL) { showMessage("You've already reached 1000!", 2000, false); return; }

  const color = PALETTE[selectedColor];
  cranes[color] = (cranes[color] || 0) + 1;
  lastAddedColor = color;
  serverSave();
  updateDisplay();
  updateSwatchCounts();
  renderFlock();

  window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });

  countEl.classList.add("flash");
  setTimeout(() => countEl.classList.remove("flash"), 180);

  btnPlus.classList.remove("pop");
  void btnPlus.offsetWidth;
  btnPlus.classList.add("pop");

  const n = totalCranes();
  if (MILESTONES[n]) {
    showMessage(MILESTONES[n], 4000, true);
    spawnParticles(35, true, color);
    if (n === GOAL) launchConfetti();
  } else {
    showMessage(ENCOURAGEMENTS[Math.floor(Math.random() * ENCOURAGEMENTS.length)], 1500, false);
    spawnParticles(8, false, color);
  }
}

function removeCrane() {
  if (!startupEl.classList.contains("hidden")) return;
  const color = PALETTE[selectedColor];
  if (!cranes[color] || cranes[color] <= 0) {
    showMessage("No " + PALETTE_NAMES[selectedColor] + " cranes to remove", 1500, false);
    return;
  }
  cranes[color]--;
  if (cranes[color] <= 0) delete cranes[color];
  lastAddedColor = null;
  serverSave();
  updateDisplay();
  updateSwatchCounts();
  renderFlock();
  showMessage("Removed " + PALETTE_NAMES[selectedColor] + ". Count: " + totalCranes(), 1500, false);
}

btnPlus.addEventListener("click", addCrane);
btnMinus.addEventListener("click", removeCrane);
document.addEventListener("keydown", e => {
  if (e.target.tagName === "INPUT") return;
  if (e.code === "Space" || e.key === "Enter") { e.preventDefault(); addCrane(); }
  if (e.key === "-") removeCrane();
  const num = parseInt(e.key);
  if (num >= 1 && num <= 6) selectColor(num - 1);
});

// ---- Particles ----
function spawnParticles(n, burst, baseColor) {
  const rect = counterArea.getBoundingClientRect();
  const cx = rect.left + rect.width / 2;
  const cy = rect.top + rect.height / 2 - 10;
  const colors = burst ? PALETTE : [baseColor];
  for (let i = 0; i < n; i++) {
    const el = document.createElement("div");
    el.className = "particle";
    const size = burst ? (3 + Math.random() * 8) : (3 + Math.random() * 5);
    el.style.width = size + "px"; el.style.height = size + "px";
    el.style.background = colors[Math.floor(Math.random() * colors.length)];
    el.style.left = (cx + (Math.random() - 0.5) * 60) + "px";
    el.style.top = cy + "px";
    document.body.appendChild(el);
    const vx = (Math.random() - 0.5) * (burst ? 14 : 6);
    const vy = -(2 + Math.random() * (burst ? 10 : 5));
    animateParticle(el, parseFloat(el.style.left), cy, vx, vy);
  }
}
function animateParticle(el, x, y, vx, vy) {
  let life = 1;
  const decay = 0.015 + Math.random() * 0.025;
  function tick() {
    x += vx; y += vy; vy += 0.2; life -= decay;
    if (life <= 0) { el.remove(); return; }
    el.style.left = x + "px"; el.style.top = y + "px";
    el.style.opacity = life; el.style.transform = "scale(" + life + ")";
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}

function launchConfetti() {
  for (let i = 0; i < 120; i++) {
    const el = document.createElement("div");
    el.className = "confetti-piece";
    el.style.left = Math.random() * 100 + "vw";
    el.style.background = PALETTE[Math.floor(Math.random() * PALETTE.length)];
    el.style.animationDuration = (2 + Math.random() * 3) + "s";
    el.style.animationDelay = (Math.random() * 1.5) + "s";
    el.style.width = (6 + Math.random() * 8) + "px";
    el.style.height = (12 + Math.random() * 14) + "px";
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 6000);
  }
}

init();
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/load":
            cranes = load_cranes()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"cranes": cranes}).encode())
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML.encode())

    def do_POST(self):
        if self.path == "/save":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            data = json.loads(body)
            cranes_dict = data.get("cranes", {})
            # validate: only keep known hex colors with int counts
            clean = {}
            for k, v in cranes_dict.items():
                if isinstance(k, str) and k.startswith("#") and isinstance(v, (int, float)):
                    val = int(v)
                    if val > 0:
                        clean[k] = val
                if sum(clean.values()) > GOAL:
                    break
            save_cranes(clean)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass


def main():
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}"
    print(f"Senbazuru running at {url}")
    print("Press Ctrl+C to stop.\n")
    webbrowser.open(url)
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()


if __name__ == "__main__":
    main()
