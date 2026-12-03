"""Interactive HTML5 Canvas animations for Token Bucket and Leaky Bucket simulators."""
import json
import streamlit.components.v1 as components

MAX_ANIM_PACKETS = 200


def _prep_records(records):
    """Extract lightweight JSON-serializable dicts for the JS animation."""
    out = []
    for r in records[:MAX_ANIM_PACKETS]:
        out.append({
            "no": int(r["no"]),
            "arrival": float(r["arrival"]),
            "size": float(r["size"]),
            "start": None if r["start"] is None else float(r["start"]),
            "finish": None if r["finish"] is None else float(r["finish"]),
            "wait": None if r["wait"] is None else float(r["wait"]),
            "tokens": None if r.get("tokens") is None else float(r["tokens"]),
            "tokens_left": None if r.get("tokens_left") is None else float(r["tokens_left"]),
            "status": r["status"],
            "note": r.get("note", ""),
        })
    return out


def _max_time(records_list):
    t_max = 1.0
    for recs in records_list:
        for r in recs:
            t_max = max(t_max, r["arrival"] + 0.8)
            if r["finish"] is not None:
                t_max = max(t_max, r["finish"] + 0.8)
            elif r["start"] is not None:
                t_max = max(t_max, r["start"] + 0.8)
    return round(t_max, 3)


_SHARED_CSS = """
  * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  body { margin: 0; padding: 6px; background: transparent; }
  .card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 12px 14px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
  }
  .controls {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }
  button {
    background: #2563eb;
    color: #fff;
    border: none;
    border-radius: 7px;
    padding: 6px 14px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.15s;
  }
  button:hover { background: #1d4ed8; }
  button.secondary { background: #64748b; }
  button.secondary:hover { background: #475569; }
  select {
    padding: 5px 8px;
    border-radius: 7px;
    border: 1px solid #cbd5e1;
    font-size: 13px;
    background: #fff;
    color: #1e293b;
  }
  input[type="range"] { flex: 1; min-width: 140px; accent-color: #2563eb; cursor: pointer; }
  .clock { font-size: 13px; font-weight: 600; color: #334155; min-width: 124px; text-align: right; font-variant-numeric: tabular-nums; }
  .legend {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
    font-size: 12px;
    color: #475569;
  }
  .legend-items { display: flex; gap: 14px; flex-wrap: wrap; align-items: center; }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 4px; vertical-align: middle; }
  .event-pill {
    background: #f1f5f9;
    border: 1px solid #e2e8f0;
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 12px;
    color: #1e293b;
    font-weight: 500;
  }
"""


def render_token_bucket_animation(records, rate, capacity, initial_tokens=None, height=400):
    """Render an interactive Token Bucket animation for Q1."""
    recs = _prep_records(records)
    init_tok = float(capacity) if initial_tokens is None else min(float(initial_tokens), float(capacity))
    t_max = _max_time([recs])
    payload = json.dumps({
        "records": recs,
        "rate": float(rate),
        "capacity": float(capacity),
        "initial": init_tok,
        "tMax": t_max,
    })

    html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_SHARED_CSS}
  canvas {{ width: 100%; height: 280px; display: block; border-radius: 8px; background: #f8fafc; border: 1px solid #f1f5f9; }}
</style>
</head>
<body>
<div class="card">
  <div class="controls">
    <button id="playBtn">Play</button>
    <button id="resetBtn" class="secondary">Reset</button>
    <label style="font-size:13px;color:#475569;">Speed:
      <select id="speedSel">
        <option value="0.25">0.25x</option>
        <option value="0.5" selected>0.5x</option>
        <option value="1">1x</option>
        <option value="2">2x</option>
      </select>
    </label>
    <input id="scrubber" type="range" min="0" max="1000" value="0" />
    <span class="clock" id="clockTxt">t = 0.00s</span>
  </div>
  <canvas id="cv"></canvas>
  <div class="legend">
    <div class="legend-items">
      <span><span class="dot" style="background:#f59e0b;border-radius:50%;"></span>Tokens (+{rate:g} B/s)</span>
      <span><span class="dot" style="background:#dcfce7;border:1px solid #16a34a;"></span>Immediate</span>
      <span><span class="dot" style="background:#ffedd5;border:1px solid #ea580c;"></span>Delayed (waiting)</span>
      <span><span class="dot" style="background:#e2e8f0;border:1px solid #dc2626;"></span>Dropped</span>
    </div>
    <span class="event-pill" id="eventTxt">Press Play to start</span>
  </div>
</div>

<script>
const DATA = {payload};
const canvas = document.getElementById("cv");
const ctx = canvas.getContext("2d");
const playBtn = document.getElementById("playBtn");
const resetBtn = document.getElementById("resetBtn");
const speedSel = document.getElementById("speedSel");
const scrubber = document.getElementById("scrubber");
const clockTxt = document.getElementById("clockTxt");
const eventTxt = document.getElementById("eventTxt");

let t = 0;
let playing = false;
let lastTs = null;

function resize() {{
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}}
window.addEventListener("resize", () => {{ resize(); draw(); }});

function tokensAt(time) {{
  let lastT = 0;
  let lvl = DATA.initial;
  for (const r of DATA.records) {{
    if (r.status === "Dropped" || r.start === null) continue;
    if (r.start <= time) {{
      lastT = r.start;
      lvl = r.tokens_left;
    }} else break;
  }}
  return Math.min(DATA.capacity, lvl + DATA.rate * Math.max(0, time - lastT));
}}

function drawRoundRect(x, y, w, h, r, fill, stroke) {{
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  if (fill) {{ ctx.fillStyle = fill; ctx.fill(); }}
  if (stroke) {{ ctx.strokeStyle = stroke; ctx.lineWidth = 1.5; ctx.stroke(); }}
}}

function drawArrow(x1, y, x2, color) {{
  ctx.strokeStyle = color;
  ctx.lineWidth = 2;
  ctx.setLineDash([6, 5]);
  ctx.beginPath();
  ctx.moveTo(x1, y);
  ctx.lineTo(x2, y);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(x2, y);
  ctx.lineTo(x2 - 7, y - 4);
  ctx.lineTo(x2 - 7, y + 4);
  ctx.closePath();
  ctx.fill();
}}

function latestEventAt(time) {{
  let msg = "Ready — press Play or drag slider";
  let bestT = -1;
  for (const r of DATA.records) {{
    if (r.arrival <= time && r.arrival >= bestT) {{
      bestT = r.arrival;
      if (r.status === "Dropped") msg = `Packet #${{r.no}} (${{r.size}} B) → Dropped (${{r.note || "full"}})`;
      else if (r.status === "Delayed") msg = `Packet #${{r.no}} (${{r.size}} B) → Queued (needs tokens)`;
      else msg = `Packet #${{r.no}} (${{r.size}} B) → Sent immediately`;
    }}
    if (r.status === "Delayed" && r.start !== null && r.start <= time && r.start >= bestT) {{
      bestT = r.start;
      msg = `Packet #${{r.no}} (${{r.size}} B) → Sent after ${{r.wait.toFixed(2)}}s wait`;
    }}
  }}
  return msg;
}}

function draw() {{
  const W = canvas.getBoundingClientRect().width;
  const H = canvas.getBoundingClientRect().height;
  ctx.clearRect(0, 0, W, H);

  const tok = tokensAt(t);
  const fillFrac = Math.max(0, Math.min(1, tok / DATA.capacity));

  const laneY = H * 0.60;
  const bx = W * 0.45;
  const bw = 104;
  const bh = 122;
  const by = laneY - bh * 0.54;

  // Lanes + arrows
  drawArrow(20, laneY, bx - 10, "#94a3b8");
  drawArrow(bx + bw + 10, laneY, W - 20, "#94a3b8");

  ctx.fillStyle = "#64748b";
  ctx.font = "600 11px sans-serif";
  ctx.textAlign = "left";
  ctx.fillText("INCOMING PACKETS", 22, laneY - 26);
  ctx.textAlign = "right";
  ctx.fillText("SHAPED OUTPUT", W - 22, laneY - 26);

  // Token Generator tap above bucket
  const tapX = bx + bw / 2;
  const tapY = 24;
  drawRoundRect(tapX - 58, 6, 116, 22, 11, "#fef3c7", "#f59e0b");
  ctx.fillStyle = "#92400e";
  ctx.font = "bold 11px sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(`Tokens +${{DATA.rate}} B/s`, tapX, 21);

  if (tok < DATA.capacity - 1e-6) {{
    const dropSpan = Math.max(12, by - tapY - 6);
    for (let k = 0; k < 3; k++) {{
      const p = ((t * 2.2 + k / 3) % 1);
      const dy = tapY + 6 + p * dropSpan;
      ctx.beginPath();
      ctx.arc(tapX, dy, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = "#f59e0b";
      ctx.fill();
      ctx.strokeStyle = "#b45309";
      ctx.lineWidth = 1;
      ctx.stroke();
    }}
  }} else {{
    ctx.fillStyle = "#16a34a";
    ctx.font = "bold 10px sans-serif";
    ctx.fillText("BUCKET FULL", tapX, by - 6);
  }}

  // Bucket container
  drawRoundRect(bx, by, bw, bh, 10, "#ffffff", "#334155");
  const waterH = (bh - 4) * fillFrac;
  if (waterH > 0) {{
    ctx.save();
    ctx.beginPath();
    ctx.roundRect(bx + 2, by + 2, bw - 4, bh - 4, 8);
    ctx.clip();
    const grad = ctx.createLinearGradient(0, by + bh - waterH, 0, by + bh);
    grad.addColorStop(0, "rgba(245, 158, 11, 0.38)");
    grad.addColorStop(1, "rgba(37, 99, 235, 0.25)");
    ctx.fillStyle = grad;
    ctx.fillRect(bx + 2, by + bh - 2 - waterH, bw - 4, waterH);
    ctx.fillStyle = "#d97706";
    ctx.fillRect(bx + 2, by + bh - 2 - waterH, bw - 4, 3);
    ctx.restore();
  }}

  ctx.fillStyle = "#0f172a";
  ctx.font = "bold 12px sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(`${{Math.round(tok)}} / ${{Math.round(DATA.capacity)}} B`, tapX, by + bh / 2 + 4);
  ctx.fillStyle = "#475569";
  ctx.font = "600 11px sans-serif";
  ctx.fillText("Token Bucket", tapX, by + bh + 16);

  // Packets
  let sentCount = 0, queuedCount = 0, droppedCount = 0;
  const travelIn = 0.55;
  const travelOut = 0.75;
  const queuePackets = [];

  for (const r of DATA.records) {{
    if (r.status === "Dropped") {{
      if (t >= r.arrival) {{
        droppedCount++;
        const dt = t - r.arrival;
        if (dt < 0.9) {{
          const px = bx - 26;
          const py = laneY + dt * 90;
          ctx.globalAlpha = Math.max(0, 1 - dt / 0.9);
          drawRoundRect(px - 20, py - 12, 40, 24, 6, "#fee2e2", "#dc2626");
          ctx.fillStyle = "#991b1b";
          ctx.font = "bold 11px sans-serif";
          ctx.fillText(`#${{r.no}} ✕`, px, py + 4);
          ctx.globalAlpha = 1;
        }}
      }} else if (r.arrival - t <= travelIn) {{
        const frac = 1 - (r.arrival - t) / travelIn;
        const px = 30 + frac * (bx - 56);
        drawRoundRect(px - 19, laneY - 12, 38, 24, 6, "#f1f5f9", "#64748b");
        ctx.fillStyle = "#334155";
        ctx.font = "bold 11px sans-serif";
        ctx.fillText(`#${{r.no}}`, px, laneY + 4);
      }}
      continue;
    }}

    if (t < r.arrival) {{
      if (r.arrival - t <= travelIn) {{
        const frac = 1 - (r.arrival - t) / travelIn;
        const px = 30 + frac * (bx - 56);
        drawRoundRect(px - 19, laneY - 12, 38, 24, 6, "#dbeafe", "#2563eb");
        ctx.fillStyle = "#1e3a8a";
        ctx.font = "bold 11px sans-serif";
        ctx.fillText(`#${{r.no}}`, px, laneY + 4);
      }}
    }} else if (t < r.start) {{
      queuedCount++;
      queuePackets.push(r);
    }} else {{
      sentCount++;
      const dt = t - r.start;
      if (dt <= travelOut) {{
        const frac = dt / travelOut;
        const px = bx + bw + 22 + frac * (W - 46 - (bx + bw + 22));
        const isImm = r.status === "Immediate";
        drawRoundRect(px - 19, laneY - 12, 38, 24, 6, isImm ? "#dcfce7" : "#ffedd5", isImm ? "#16a34a" : "#ea580c");
        ctx.fillStyle = isImm ? "#166534" : "#9a3412";
        ctx.font = "bold 11px sans-serif";
        ctx.fillText(`#${{r.no}}`, px, laneY + 4);
      }}
    }}
  }}

  queuePackets.slice(0, 6).forEach((r, idx) => {{
    const px = bx - 26 - idx * 42;
    if (px > 24) {{
      drawRoundRect(px - 19, laneY - 12, 38, 24, 6, "#ffedd5", "#ea580c");
      ctx.fillStyle = "#9a3412";
      ctx.font = "bold 11px sans-serif";
      ctx.fillText(`#${{r.no}}`, px, laneY + 4);
    }}
  }});

  // Top-left live counters
  ctx.textAlign = "left";
  ctx.font = "600 12px sans-serif";
  ctx.fillStyle = "#16a34a"; ctx.fillText(`Sent: ${{sentCount}}`, 16, 22);
  ctx.fillStyle = "#ea580c"; ctx.fillText(`Queued: ${{queuedCount}}`, 84, 22);
  ctx.fillStyle = "#dc2626"; ctx.fillText(`Dropped: ${{droppedCount}}`, 166, 22);

  clockTxt.textContent = `t = ${{t.toFixed(2)}}s / ${{DATA.tMax.toFixed(2)}}s`;
  scrubber.value = Math.round((t / DATA.tMax) * 1000);
  eventTxt.textContent = latestEventAt(t);
}}

function step(ts) {{
  if (!playing) {{ lastTs = null; return; }}
  if (lastTs !== null) {{
    const dt = (ts - lastTs) / 1000;
    t += dt * parseFloat(speedSel.value);
    if (t >= DATA.tMax) {{
      t = DATA.tMax;
      playing = false;
      playBtn.textContent = "Play";
    }}
    draw();
  }}
  lastTs = ts;
  if (playing) requestAnimationFrame(step);
}}

playBtn.addEventListener("click", () => {{
  if (t >= DATA.tMax) t = 0;
  playing = !playing;
  playBtn.textContent = playing ? "Pause" : "Play";
  if (playing) requestAnimationFrame(step);
}});

resetBtn.addEventListener("click", () => {{
  playing = false;
  playBtn.textContent = "Play";
  t = 0;
  draw();
}});

scrubber.addEventListener("input", () => {{
  t = (parseFloat(scrubber.value) / 1000) * DATA.tMax;
  draw();
}});

resize();
draw();
</script>
</body>
</html>
"""
    components.html(html, height=height)


def render_comparison_animation(tb_records, lb_records, rate, tb_capacity, queue_size, height=470):
    """Render side-by-side Token Bucket vs Leaky Bucket animation for Q2."""
    tb = _prep_records(tb_records)
    lb = _prep_records(lb_records)
    t_max = _max_time([tb, lb])
    payload = json.dumps({
        "tb": tb,
        "lb": lb,
        "rate": float(rate),
        "tbCap": float(tb_capacity),
        "qSize": float(queue_size),
        "tMax": t_max,
    })

    html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_SHARED_CSS}
  canvas {{ width: 100%; height: 350px; display: block; border-radius: 8px; background: #f8fafc; border: 1px solid #f1f5f9; }}
</style>
</head>
<body>
<div class="card">
  <div class="controls">
    <button id="playBtn">Play</button>
    <button id="resetBtn" class="secondary">Reset</button>
    <label style="font-size:13px;color:#475569;">Speed:
      <select id="speedSel">
        <option value="0.25">0.25x</option>
        <option value="0.5">0.5x</option>
        <option value="1" selected>1x</option>
        <option value="2">2x</option>
        <option value="5">5x</option>
      </select>
    </label>
    <input id="scrubber" type="range" min="0" max="1000" value="0" />
    <span class="clock" id="clockTxt">t = 0.00s</span>
  </div>
  <canvas id="cv"></canvas>
  <div class="legend">
    <div class="legend-items">
      <span><span class="dot" style="background:#f59e0b;border-radius:50%;"></span>Tokens in (+{rate:g} B/s)</span>
      <span><span class="dot" style="background:#ef4444;border-radius:50%;"></span>Steady leak ({rate:g} B/s)</span>
      <span><span class="dot" style="background:#dcfce7;border:1px solid #16a34a;"></span>Immediate</span>
      <span><span class="dot" style="background:#ffedd5;border:1px solid #ea580c;"></span>Delayed</span>
      <span><span class="dot" style="background:#fee2e2;border:1px solid #dc2626;"></span>Dropped</span>
    </div>
    <span class="event-pill">Same input traffic → different shaping</span>
  </div>
</div>

<script>
const DATA = {payload};
const canvas = document.getElementById("cv");
const ctx = canvas.getContext("2d");
const playBtn = document.getElementById("playBtn");
const resetBtn = document.getElementById("resetBtn");
const speedSel = document.getElementById("speedSel");
const scrubber = document.getElementById("scrubber");
const clockTxt = document.getElementById("clockTxt");

let t = 0;
let playing = false;
let lastTs = null;

function resize() {{
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}}
window.addEventListener("resize", () => {{ resize(); draw(); }});

function tbTokensAt(time) {{
  let lastT = 0, lvl = DATA.tbCap;
  for (const r of DATA.tb) {{
    if (r.status === "Dropped" || r.start === null) continue;
    if (r.start <= time) {{
      lastT = r.start;
      lvl = r.tokens_left;
    }} else break;
  }}
  return Math.min(DATA.tbCap, lvl + DATA.rate * Math.max(0, time - lastT));
}}

function lbLevelAt(time) {{
  let lvl = 0;
  for (const r of DATA.lb) {{
    if (r.status === "Dropped" || r.finish === null) continue;
    if (r.arrival <= time && time < r.finish) {{
      if (time <= r.start) lvl += r.size;
      else {{
        const dur = Math.max(1e-9, r.finish - r.start);
        lvl += r.size * ((r.finish - time) / dur);
      }}
    }}
  }}
  return Math.min(DATA.qSize, lvl);
}}

function drawRoundRect(x, y, w, h, r, fill, stroke) {{
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  if (fill) {{ ctx.fillStyle = fill; ctx.fill(); }}
  if (stroke) {{ ctx.strokeStyle = stroke; ctx.lineWidth = 1.5; ctx.stroke(); }}
}}

function drawArrow(x1, y, x2, color) {{
  ctx.strokeStyle = color;
  ctx.lineWidth = 2;
  ctx.setLineDash([5, 5]);
  ctx.beginPath();
  ctx.moveTo(x1, y);
  ctx.lineTo(x2, y);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(x2, y);
  ctx.lineTo(x2 - 6, y - 4);
  ctx.lineTo(x2 - 6, y + 4);
  ctx.closePath();
  ctx.fill();
}}

function drawRow(recs, label, subtitle, yCenter, W, isLeaky, bucketVal, bucketMax) {{
  const bx = W * 0.45;
  const bw = 96;
  const bh = 96;
  const by = yCenter - bh / 2;
  const midX = bx + bw / 2;

  drawArrow(18, yCenter, bx - 10, "#94a3b8");
  drawArrow(bx + bw + 10, yCenter, W - 18, "#94a3b8");

  // Falling tokens from above for Token Bucket
  if (!isLeaky) {{
    if (bucketVal < bucketMax - 1e-6) {{
      const topY = Math.max(8, by - 32);
      const span = Math.max(10, by - topY - 2);
      for (let k = 0; k < 2; k++) {{
        const p = ((t * 2.2 + k * 0.5) % 1);
        const dy = topY + p * span;
        ctx.beginPath();
        ctx.arc(midX, dy, 4, 0, Math.PI * 2);
        ctx.fillStyle = "#f59e0b";
        ctx.fill();
        ctx.strokeStyle = "#b45309";
        ctx.lineWidth = 1;
        ctx.stroke();
      }}
    }} else {{
      ctx.fillStyle = "#16a34a";
      ctx.font = "bold 10px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("FULL", midX, by - 6);
    }}
  }}

  // Bucket box
  drawRoundRect(bx, by, bw, bh, 9, "#ffffff", "#334155");
  const frac = Math.max(0, Math.min(1, bucketVal / bucketMax));
  const wh = (bh - 4) * frac;
  if (wh > 0) {{
    ctx.save();
    ctx.beginPath();
    ctx.roundRect(bx + 2, by + 2, bw - 4, bh - 4, 7);
    ctx.clip();
    ctx.fillStyle = isLeaky ? "rgba(239, 68, 68, 0.22)" : "rgba(245, 158, 11, 0.25)";
    ctx.fillRect(bx + 2, by + bh - 2 - wh, bw - 4, wh);
    ctx.fillStyle = isLeaky ? "#dc2626" : "#d97706";
    ctx.fillRect(bx + 2, by + bh - 2 - wh, bw - 4, 3);
    ctx.restore();
  }}

  // Steady leak droplets below Leaky Bucket when draining
  if (isLeaky && bucketVal > 1e-6) {{
    const startY = by + bh + 2;
    for (let k = 0; k < 2; k++) {{
      const p = ((t * 2.2 + k * 0.5) % 1);
      const dy = startY + p * 22;
      ctx.beginPath();
      ctx.arc(midX, dy, 3.5, 0, Math.PI * 2);
      ctx.fillStyle = "#ef4444";
      ctx.fill();
    }}
  }}

  // Row titles
  ctx.fillStyle = "#0f172a";
  ctx.font = "bold 13px sans-serif";
  ctx.textAlign = "left";
  ctx.fillText(label, 18, by + 6);
  ctx.fillStyle = "#64748b";
  ctx.font = "11px sans-serif";
  ctx.fillText(subtitle, 18, by + 21);

  ctx.textAlign = "center";
  ctx.font = "bold 11px sans-serif";
  ctx.fillStyle = isLeaky ? "#b91c1c" : "#92400e";
  ctx.fillText(`${{Math.round(bucketVal)}} / ${{Math.round(bucketMax)}} B`, midX, yCenter + 4);

  // Packets
  let sent = 0, queued = 0, dropped = 0;
  const travelIn = 0.45;
  const travelOut = 0.65;
  const qList = [];

  for (const r of recs) {{
    if (r.status === "Dropped") {{
      if (t >= r.arrival) {{
        dropped++;
        const dt = t - r.arrival;
        if (dt < 0.7) {{
          const px = bx - 22;
          const py = yCenter + dt * 72;
          ctx.globalAlpha = Math.max(0, 1 - dt / 0.7);
          drawRoundRect(px - 16, py - 10, 32, 20, 5, "#fee2e2", "#dc2626");
          ctx.fillStyle = "#991b1b";
          ctx.font = "bold 10px sans-serif";
          ctx.fillText(`#${{r.no}} ✕`, px, py + 3);
          ctx.globalAlpha = 1;
        }}
      }} else if (r.arrival - t <= travelIn) {{
        const fracIn = 1 - (r.arrival - t) / travelIn;
        const px = 28 + fracIn * (bx - 50);
        drawRoundRect(px - 15, yCenter - 10, 30, 20, 5, "#f1f5f9", "#64748b");
        ctx.fillStyle = "#334155";
        ctx.font = "bold 10px sans-serif";
        ctx.fillText(`#${{r.no}}`, px, yCenter + 3);
      }}
      continue;
    }}

    if (t < r.arrival) {{
      if (r.arrival - t <= travelIn) {{
        const fracIn = 1 - (r.arrival - t) / travelIn;
        const px = 28 + fracIn * (bx - 50);
        drawRoundRect(px - 15, yCenter - 10, 30, 20, 5, "#dbeafe", "#2563eb");
        ctx.fillStyle = "#1e3a8a";
        ctx.font = "bold 10px sans-serif";
        ctx.fillText(`#${{r.no}}`, px, yCenter + 3);
      }}
    }} else if (t < r.start) {{
      queued++;
      qList.push(r);
    }} else {{
      sent++;
      const dt = t - r.start;
      if (dt <= travelOut) {{
        const fracOut = dt / travelOut;
        const px = bx + bw + 20 + fracOut * (W - 38 - (bx + bw + 20));
        const isImm = r.status === "Immediate";
        drawRoundRect(px - 15, yCenter - 10, 30, 20, 5, isImm ? "#dcfce7" : "#ffedd5", isImm ? "#16a34a" : "#ea580c");
        ctx.fillStyle = isImm ? "#166534" : "#9a3412";
        ctx.font = "bold 10px sans-serif";
        ctx.fillText(`#${{r.no}}`, px, yCenter + 3);
      }}
    }}
  }}

  qList.slice(0, 5).forEach((r, idx) => {{
    const px = bx - 24 - idx * 35;
    if (px > 18) {{
      drawRoundRect(px - 15, yCenter - 10, 30, 20, 5, "#ffedd5", "#ea580c");
      ctx.fillStyle = "#9a3412";
      ctx.font = "bold 10px sans-serif";
      ctx.fillText(`#${{r.no}}`, px, yCenter + 3);
    }}
  }});

  ctx.textAlign = "left";
  ctx.font = "600 11px sans-serif";
  ctx.fillStyle = "#16a34a"; ctx.fillText(`Sent: ${{sent}}`, 18, by + bh + 16);
  ctx.fillStyle = "#ea580c"; ctx.fillText(`Queued: ${{queued}}`, 84, by + bh + 16);
  ctx.fillStyle = "#dc2626"; ctx.fillText(`Dropped: ${{dropped}}`, 164, by + bh + 16);
}}

function draw() {{
  const W = canvas.getBoundingClientRect().width;
  const H = canvas.getBoundingClientRect().height;
  ctx.clearRect(0, 0, W, H);

  drawRow(DATA.tb, "Token Bucket", "Allows bursts up to B", H * 0.27, W, false, tbTokensAt(t), DATA.tbCap);
  ctx.strokeStyle = "#e2e8f0";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(16, H * 0.51);
  ctx.lineTo(W - 16, H * 0.51);
  ctx.stroke();
  drawRow(DATA.lb, "Leaky Bucket", "Smooths output to rate r", H * 0.74, W, true, lbLevelAt(t), DATA.qSize);

  clockTxt.textContent = `t = ${{t.toFixed(2)}}s / ${{DATA.tMax.toFixed(2)}}s`;
  scrubber.value = Math.round((t / DATA.tMax) * 1000);
}}

function step(ts) {{
  if (!playing) {{ lastTs = null; return; }}
  if (lastTs !== null) {{
    const dt = (ts - lastTs) / 1000;
    t += dt * parseFloat(speedSel.value);
    if (t >= DATA.tMax) {{
      t = DATA.tMax;
      playing = false;
      playBtn.textContent = "Play";
    }}
    draw();
  }}
  lastTs = ts;
  if (playing) requestAnimationFrame(step);
}}

playBtn.addEventListener("click", () => {{
  if (t >= DATA.tMax) t = 0;
  playing = !playing;
  playBtn.textContent = playing ? "Pause" : "Play";
  if (playing) requestAnimationFrame(step);
}});

resetBtn.addEventListener("click", () => {{
  playing = false;
  playBtn.textContent = "Play";
  t = 0;
  draw();
}});

scrubber.addEventListener("input", () => {{
  t = (parseFloat(scrubber.value) / 1000) * DATA.tMax;
  draw();
}});

resize();
draw();
</script>
</body>
</html>
"""
    components.html(html, height=height)
