
import os
from flask import Flask, request, jsonify, render_template_string
from time import time
from collections import deque

app = Flask(__name__)

people = {}
events = deque(maxlen=1000)

def now():
    return time()

def ago(seconds):
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds}s ago"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    return f"{hours}h ago"

@app.after_request
def no_cache(resp):
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp

@app.get("/health")
def health():
    return jsonify({"ok": True})

@app.post("/heartbeat")
def heartbeat():
    data = request.get_json(force=True, silent=True) or {}
    uid = data.get("user_id")
    name = data.get("name", "Anon")
    if not uid:
        return jsonify({"error": "missing user_id"}), 400
    people[uid] = {"name": name, "last": now()}
    return jsonify({"ok": True})

@app.post("/session/start")
def session_start():
    return heartbeat()

@app.post("/event")
def event():
    data = request.get_json(force=True, silent=True) or {}
    uid = data.get("user_id")
    name = data.get("name", "Anon")
    ts = float(data.get("ts", now()))
    ev = {
        "uid": uid or "unknown",
        "name": name,
        "ts": ts,
        "event": data.get("event", "activity"),
        "deck": data.get("deck"),
        "ease": data.get("ease"),
    }
    events.appendleft(ev)
    if uid:
        people[uid] = {"name": name, "last": ts}
    return jsonify({"ok": True})

@app.get("/feed.json")
def feed_json():
    t = now()
    online = [
        {"uid": uid, "name": p["name"], "last": p["last"], "ago": int(t - p["last"])}
        for uid, p in people.items()
        if t - p["last"] < 60
    ]
    evs = list(events)
    return jsonify({"online": online, "events": evs})

@app.get("/")
def index():
    tpl = '''
<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Friends Activity</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <style>
    body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; max-width: 760px; margin: 2rem auto; padding: 0 1rem; }
    h1, h2 { margin: 0.5rem 0; }
    ul { padding-left: 1.2rem; }
    .pill { display:inline-block; padding: 2px 8px; border-radius: 999px; background: #eee; margin-left: 6px; font-size: 12px; }
    .muted { color: #666; }
    .small { font-size: 12px; }
  </style>
</head>
<body>
  <h1>Friends Activity</h1>
  <div id="status" class="muted small">connecting…</div>

  <h2>Online now</h2>
  <ul id="online">
    <li>—</li>
  </ul>

  <h2>Recent activity</h2>
  <ul id="events">
    <li>—</li>
  </ul>

<script>
const onlineEl = document.getElementById('online');
const eventsEl = document.getElementById('events');
const statusEl = document.getElementById('status');
const me = new URLSearchParams(location.search).get('me') || '';

function esc(s){
  return (s==null?'':String(s)).replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",""":"&quot;","'":"&#39;"}[m]));
}
function fmtAgo(sec){
  sec = Math.max(0, +sec|0);
  if (sec < 60) return sec+"s ago";
  const m = (sec/60)|0;
  if (m < 60) return m+"m ago";
  const h = (m/60)|0;
  return h+"h ago";
}
function render(data){
  statusEl.textContent = "live";
  if (!data || !Array.isArray(data.online) || data.online.length===0){
    onlineEl.innerHTML = "<li>Nobody online.</li>";
  } else {
    onlineEl.innerHTML = data.online.map(o => {
      const you = (o.uid===me) ? " (you)" : "";
      return `<li>${esc(o.name)}${you} <span class="pill">active ${fmtAgo(o.ago)}</span></li>`;
    }).join("");
  }
  const evs = (data && Array.isArray(data.events)) ? data.events.slice(0,40) : [];
  if (evs.length===0){
    eventsEl.innerHTML = "<li>No activity yet.</li>";
  } else {
    eventsEl.innerHTML = evs.map(e => {
      const ease = (e.ease==null) ? "" : ` (ease=${e.ease})`;
      const deck = e.deck ? ` in <em>${esc(e.deck)}</em>` : "";
      return `<li><strong>${esc(e.name)}</strong> answered a card${deck}${ease}</li>`;
    }).join("");
  }
}
async function refresh(){
  try{
    const res = await fetch('/feed.json', {cache: 'no-store'});
    if (!res.ok) throw new Error("bad response");
    const data = await res.json();
    render(data);
  }catch(e){
    statusEl.textContent = "reconnecting…";
  }
}
setInterval(refresh, 5000);
refresh();
</script>
</body>
</html>
'''
    return render_template_string(tpl)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5001"))
    app.run(host="0.0.0.0", port=port)
