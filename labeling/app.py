"""Keyboard-first labeling tool (stdlib only). Based on the original labeling_app.py.

  uv run python labeling/app.py --batch batch1 --rater jakob

Reads   private/samples/<batch>.json                (items incl. student text; private)
Writes  private/ratings/<batch>/<rater>.json        (full rating incl. notes; private)
        data/labels/human/<batch>/<rater>.csv       (item_id, rater, verdict, score ONLY;
                                                     committable - notes are NOT exported)
Items are shown in file order; raters never see AI/production verdicts or other raters.
Works for any batch size: just put a new private/samples/<batch>.json next to batch1.
"""
import argparse
import csv
import http.server
import json
import os
import shutil
import socketserver
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grader_audit import paths  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--batch", default="batch1")
ap.add_argument("--rater", required=True, help="rater id, e.g. r1 / jakob")
ap.add_argument("--port", type=int, default=8765)
ARGS = ap.parse_args()
paths.assert_private_outside_repo()

SAMPLE = paths.SAMPLES_PRIVATE / f"{ARGS.batch}.json"
DATA_PATH = paths.RATINGS_PRIVATE / ARGS.batch / f"{ARGS.rater}.json"
CSV_PATH = paths.HUMAN_LABELS / ARGS.batch / f"{ARGS.rater}.csv"


def load_data():
    if DATA_PATH.exists():
        with open(DATA_PATH, encoding="utf-8") as f:
            return json.load(f)
    with open(SAMPLE, encoding="utf-8") as f:  # first start: fresh copy without any ratings
        data = json.load(f)
    for it in data["items"]:
        it["rating"] = {}
    data["rater"] = ARGS.rater
    return data


def export_csv(data):
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "rater", "verdict", "score"])
        for it in data["items"]:
            r = it.get("rating") or {}
            if r.get("verdict"):
                s = r.get("score_0_1")
                w.writerow([it["item_id"], ARGS.rater, r["verdict"], "" if s is None else s])


def save_data(data):
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DATA_PATH.exists():
        shutil.copy2(DATA_PATH, str(DATA_PATH) + ".bak")
    tmp = str(DATA_PATH) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, DATA_PATH)
    export_csv(data)


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Grader Labeler</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style>
    :root {
      --bg: #0f172a;
      --card-bg: #1e293b;
      --card-border: #334155;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --accent-correct: #10b981;
      --accent-correct-hover: #059669;
      --accent-incorrect: #ef4444;
      --accent-incorrect-hover: #dc2626;
      --primary: #3b82f6;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    body { background: var(--bg); color: var(--text); min-height: 100vh; display: flex; flex-direction: column; }
    
    /* Top bar */
    header {
      background: #1e293b;
      border-bottom: 1px solid var(--card-border);
      padding: 12px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      position: sticky;
      top: 0;
      z-index: 100;
    }
    .header-left { display: flex; align-items: center; gap: 16px; }
    .badge { background: #3b82f6; color: white; padding: 4px 10px; border-radius: 9999px; font-weight: 700; font-size: 0.85rem; }
    .progress-bar-container { width: 220px; height: 10px; background: #334155; border-radius: 9999px; overflow: hidden; }
    .progress-bar-fill { height: 100%; background: #10b981; transition: width 0.3s; width: 0%; }
    .progress-text { font-size: 0.85rem; color: var(--text-muted); }
    .save-indicator { font-size: 0.85rem; color: #10b981; font-weight: 500; min-width: 140px; text-align: right; }

    /* Main Container */
    main {
      flex: 1;
      max-width: 1400px;
      margin: 0 auto;
      width: 100%;
      padding: 24px;
      display: grid;
      grid-template-columns: 1.1fr 1fr;
      gap: 24px;
    }

    @media (max-width: 900px) {
      main { grid-template-columns: 1fr; }
    }

    .card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 16px;
      box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
    }

    .card-title {
      font-size: 0.85rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-muted);
      font-weight: 700;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .scenario-box {
      background: #0f172a;
      border-left: 4px solid #f59e0b;
      padding: 12px 16px;
      border-radius: 0 8px 8px 0;
      font-size: 0.95rem;
      color: #cbd5e1;
    }

    .question-box {
      font-size: 1.2rem;
      line-height: 1.5;
      font-weight: 600;
      color: #fff;
    }

    .criteria-box ul {
      list-style-type: none;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .criteria-box li {
      background: #0f172a;
      padding: 10px 14px;
      border-radius: 8px;
      border: 1px solid #334155;
      font-size: 0.9rem;
      color: #e2e8f0;
      display: flex;
      gap: 10px;
    }
    .criteria-box li::before {
      content: "✓";
      color: #38bdf8;
      font-weight: bold;
    }

    .reference-box {
      background: #182234;
      border: 1px solid #2563eb40;
      border-radius: 8px;
      padding: 14px;
      font-size: 0.95rem;
      line-height: 1.5;
      color: #cbd5e1;
    }

    /* Right column: Learner response & rating */
    .learner-card {
      border: 2px solid #3b82f6;
      background: #1e293b;
    }

    .learner-answer {
      background: #0f172a;
      border-radius: 8px;
      padding: 18px;
      font-size: 1.25rem;
      line-height: 1.6;
      color: #f1f5f9;
      white-space: pre-wrap;
      border: 1px solid #475569;
      min-height: 120px;
    }

    .lang-badge {
      font-size: 0.75rem;
      background: #475569;
      color: #e2e8f0;
      padding: 2px 8px;
      border-radius: 4px;
    }

    /* Action Buttons */
    .action-panel {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
      margin-top: 8px;
    }

    .btn {
      padding: 18px 24px;
      border-radius: 10px;
      font-size: 1.15rem;
      font-weight: 700;
      cursor: pointer;
      border: none;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 4px;
      transition: all 0.15s ease;
      color: white;
      outline: none;
    }

    .btn:active { transform: scale(0.98); }
    .btn-kbd { font-size: 0.8rem; opacity: 0.8; font-weight: normal; background: rgba(0,0,0,0.25); padding: 2px 8px; border-radius: 4px; }

    .btn-correct { background: var(--accent-correct); }
    .btn-correct:hover { background: var(--accent-correct-hover); }
    .btn-correct.active { ring: 4px solid #34d399; box-shadow: 0 0 15px rgba(16, 185, 129, 0.5); }

    .btn-incorrect { background: var(--accent-incorrect); }
    .btn-incorrect:hover { background: var(--accent-incorrect-hover); }
    .btn-incorrect.active { ring: 4px solid #f87171; box-shadow: 0 0 15px rgba(239, 68, 68, 0.5); }

    .optional-inputs {
      display: grid;
      grid-template-columns: 120px 1fr;
      gap: 12px;
      align-items: center;
      background: #0f172a;
      padding: 12px;
      border-radius: 8px;
    }
    .optional-inputs label { font-size: 0.85rem; color: var(--text-muted); }
    .optional-inputs input {
      background: #1e293b;
      border: 1px solid #475569;
      color: white;
      padding: 8px 12px;
      border-radius: 6px;
      font-size: 0.95rem;
      outline: none;
    }
    .optional-inputs input:focus { border-color: #3b82f6; }

    /* Nav bar & item overview */
    footer {
      background: #1e293b;
      border-top: 1px solid var(--card-border);
      padding: 14px 24px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .footer-nav {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .nav-btn {
      background: #334155;
      color: white;
      border: none;
      padding: 8px 18px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 0.9rem;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .nav-btn:hover { background: #475569; }

    .grid-overview {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      max-height: 100px;
      overflow-y: auto;
      padding: 4px 0;
    }
    .grid-dot {
      width: 28px;
      height: 28px;
      border-radius: 6px;
      background: #334155;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 0.75rem;
      font-weight: 700;
      cursor: pointer;
      color: #94a3b8;
      transition: all 0.1s;
    }
    .grid-dot:hover { transform: scale(1.1); color: white; }
    .grid-dot.current { border: 2px solid #38bdf8; }
    .grid-dot.correct { background: #065f46; color: #6ee7b7; }
    .grid-dot.incorrect { background: #7f1d1d; color: #fca5a5; }

    /* Help Drawer */
    .shortcuts-banner {
      font-size: 0.8rem;
      color: var(--text-muted);
      text-align: center;
      display: flex;
      justify-content: center;
      gap: 16px;
    }
    kbd {
      background: #334155;
      color: #f1f5f9;
      padding: 2px 6px;
      border-radius: 4px;
      font-family: monospace;
      font-weight: bold;
    }
  </style>
</head>
<body>

<header>
  <div class="header-left">
    <span class="badge" id="rater-badge">Rater</span>
    <span id="item-title" style="font-weight: 700; font-size: 1.1rem;">Item 1</span>
    <div class="progress-bar-container">
      <div id="progress-bar" class="progress-bar-fill"></div>
    </div>
    <span id="progress-stats" class="progress-text">0 rated (0%)</span>
  </div>
  <div class="header-right">
    <span id="save-indicator" class="save-indicator">Synced</span>
  </div>
</header>

<main>
  <!-- Left Side: Standard & Criteria -->
  <div class="card">
    <div class="card-title">
      <span>Question & Rubric Reference</span>
      <span id="item-id-badge" style="color: #38bdf8; font-family: monospace;">H001</span>
    </div>

    <div id="scenario-container" class="scenario-box" style="display: none;">
      <strong>Scenario:</strong> <span id="scenario-text"></span>
    </div>

    <div>
      <div style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 6px;">QUESTION:</div>
      <div id="question-text" class="question-box"></div>
    </div>

    <div>
      <div style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 6px;">EVALUATION CRITERIA:</div>
      <div class="criteria-box">
        <ul id="criteria-list"></ul>
      </div>
    </div>

    <div>
      <div style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 6px;">REFERENCE ANSWER:</div>
      <div id="reference-text" class="reference-box"></div>
    </div>

    <div>
      <div style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 6px;">RATIONALE:</div>
      <div id="rationale-text" style="font-size: 0.88rem; color: #94a3b8; line-height: 1.4;"></div>
    </div>
  </div>

  <!-- Right Side: Student Response & Keyboard Grading -->
  <div class="card learner-card">
    <div class="card-title">
      <span>Learner's Actual Answer</span>
      <span id="language-badge" class="lang-badge">EN</span>
    </div>

    <div id="learner-answer-text" class="learner-answer"></div>

    <div class="action-panel">
      <button id="btn-correct" class="btn btn-correct" onclick="setVerdict('correct')">
        <span>CORRECT</span>
        <span class="btn-kbd">Press 1</span>
      </button>
      <button id="btn-incorrect" class="btn btn-incorrect" onclick="setVerdict('incorrect')">
        <span>INCORRECT</span>
        <span class="btn-kbd">Press 2</span>
      </button>
    </div>

    <div class="optional-inputs">
      <label for="input-score">Score (0-1):</label>
      <input type="number" id="input-score" step="0.1" min="0" max="1" placeholder="Optional (e.g. 1.0, 0.5, 0.0)" onchange="updateScore(this.value)">
      <label for="input-note">Note / Reason:</label>
      <input type="text" id="input-note" placeholder="Optional notes (Press Esc when done)" onchange="updateNote(this.value)">
    </div>

    <div class="shortcuts-banner">
      <span><kbd>1</kbd> Correct</span>
      <span><kbd>2</kbd> Incorrect</span>
      <span><kbd>3</kbd> Partial (0.5)</span>
      <span><kbd>←</kbd> Prev</span>
      <span><kbd>→</kbd> Next</span>
      <span><kbd>U</kbd> Reset</span>
    </div>
  </div>
</main>

<footer>
  <div class="footer-nav">
    <button class="nav-btn" onclick="prevItem()">&larr; Previous (<kbd>←</kbd>)</button>
    <button class="nav-btn" onclick="jumpToFirstUnrated()" style="background: #2563eb;">Jump to Next Unrated</button>
    <button class="nav-btn" onclick="nextItem()">Next (<kbd>&rarr;</kbd>) &rarr;</button>
  </div>
  <div id="grid-overview" class="grid-overview"></div>
</footer>

<script>
let state = {
  items: [],
  currentIndex: 0,
  instructions: ""
};

async function loadData() {
  const res = await fetch('/api/data');
  const data = await res.json();
  state.items = data.items || [];
  state.instructions = data.instructions || "";
  
  // Find first unrated
  const firstUnrated = state.items.findIndex(it => !it.rating || !it.rating.verdict);
  state.currentIndex = firstUnrated >= 0 ? firstUnrated : 0;
  
  render();
}

function render() {
  const it = state.items[state.currentIndex];
  if (!it) return;

  // Header stats
  const total = state.items.length;
  const ratedCount = state.items.filter(x => x.rating && x.rating.verdict).length;
  const pct = Math.round((ratedCount / total) * 100);
  
  document.getElementById('item-title').innerText = `Item ${state.currentIndex + 1} of ${total}`;
  document.getElementById('progress-bar').style.width = `${pct}%`;
  document.getElementById('progress-stats').innerText = `${ratedCount} / ${total} rated (${pct}%)`;

  // Left card details
  document.getElementById('item-id-badge').innerText = it.item_id || "";
  if (it.scenario) {
    document.getElementById('scenario-container').style.display = 'block';
    document.getElementById('scenario-text').innerText = it.scenario;
  } else {
    document.getElementById('scenario-container').style.display = 'none';
  }

  // Format question (remove markdown ** for clean display)
  document.getElementById('question-text').innerHTML = formatText(it.question);
  
  // Criteria
  const critList = document.getElementById('criteria-list');
  critList.innerHTML = '';
  (it.evaluation_criteria || []).forEach(c => {
    const li = document.createElement('li');
    li.innerText = c;
    critList.appendChild(li);
  });

  document.getElementById('reference-text').innerText = it.reference_answer || "";
  document.getElementById('rationale-text').innerText = it.rationale || "";

  // Right card details
  document.getElementById('language-badge').innerText = (it.language || "en").toUpperCase();
  document.getElementById('learner-answer-text').innerText = it.learner_answer || "[EMPTY ANSWER]";

  const rating = it.rating || {};
  const verdict = rating.verdict;
  const btnCorrect = document.getElementById('btn-correct');
  const btnIncorrect = document.getElementById('btn-incorrect');

  btnCorrect.classList.toggle('active', verdict === 'correct');
  btnIncorrect.classList.toggle('active', verdict === 'incorrect');

  document.getElementById('input-score').value = rating.score_0_1 !== null && rating.score_0_1 !== undefined ? rating.score_0_1 : '';
  document.getElementById('input-note').value = rating.note || '';

  renderGrid();
}

function formatText(t) {
  if (!t) return "";
  return t.replace(/\\*\\*(.*?)\\*\\*/g, '<strong>$1</strong>');
}

function renderGrid() {
  const grid = document.getElementById('grid-overview');
  grid.innerHTML = '';
  state.items.forEach((it, idx) => {
    const dot = document.createElement('div');
    dot.className = 'grid-dot';
    dot.innerText = idx + 1;
    if (idx === state.currentIndex) dot.classList.add('current');
    if (it.rating && it.rating.verdict === 'correct') dot.classList.add('correct');
    else if (it.rating && it.rating.verdict === 'incorrect') dot.classList.add('incorrect');
    dot.onclick = () => { state.currentIndex = idx; render(); };
    grid.appendChild(dot);
  });
}

async function saveCurrentRating(verdict, score, note, autoAdvance = true) {
  const it = state.items[state.currentIndex];
  if (!it.rating) it.rating = {};

  if (verdict !== undefined) it.rating.verdict = verdict;
  if (score !== undefined) it.rating.score_0_1 = score;
  if (note !== undefined) it.rating.note = note;

  document.getElementById('save-indicator').innerText = "Saving...";
  document.getElementById('save-indicator').style.color = "#f59e0b";

  try {
    const res = await fetch('/api/rate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        item_id: it.item_id,
        verdict: it.rating.verdict,
        score_0_1: it.rating.score_0_1,
        note: it.rating.note
      })
    });
    const result = await res.json();
    if (result.success) {
      document.getElementById('save-indicator').innerText = "✓ Saved (" + new Date().toLocaleTimeString() + ")";
      document.getElementById('save-indicator').style.color = "#10b981";
    }
  } catch (e) {
    document.getElementById('save-indicator').innerText = "⚠ Save Failed";
    document.getElementById('save-indicator').style.color = "#ef4444";
  }

  render();
  if (autoAdvance && state.currentIndex < state.items.length - 1) {
    setTimeout(() => {
      state.currentIndex++;
      render();
    }, 150);
  }
}

function setVerdict(verdict) {
  const defaultScore = verdict === 'correct' ? 1.0 : 0.0;
  const currentNote = document.getElementById('input-note').value;
  saveCurrentRating(verdict, defaultScore, currentNote, true);
}

function updateScore(val) {
  const num = val === '' ? null : parseFloat(val);
  saveCurrentRating(undefined, num, undefined, false);
}

function updateNote(val) {
  saveCurrentRating(undefined, undefined, val, false);
}

function prevItem() {
  if (state.currentIndex > 0) {
    state.currentIndex--;
    render();
  }
}

function nextItem() {
  if (state.currentIndex < state.items.length - 1) {
    state.currentIndex++;
    render();
  }
}

function jumpToFirstUnrated() {
  const idx = state.items.findIndex(it => !it.rating || !it.rating.verdict);
  if (idx >= 0) {
    state.currentIndex = idx;
    render();
  } else {
    alert("All items in this batch are labeled!");
  }
}

// Global Keyboard Navigation
window.addEventListener('keydown', (e) => {
  // If typing in inputs, ignore hotkeys except Esc/Enter
  if (document.activeElement.tagName === 'INPUT') {
    if (e.key === 'Escape' || e.key === 'Enter') {
      document.activeElement.blur();
    }
    return;
  }

  if (e.key === '1') {
    e.preventDefault();
    setVerdict('correct');
  } else if (e.key === '2') {
    e.preventDefault();
    setVerdict('incorrect');
  } else if (e.key === '3') {
    e.preventDefault();
    saveCurrentRating('correct', 0.5, undefined, true);
  } else if (e.key === 'ArrowLeft' || e.key === 'p') {
    e.preventDefault();
    prevItem();
  } else if (e.key === 'ArrowRight' || e.key === 'n') {
    e.preventDefault();
    nextItem();
  } else if (e.key === 'u' || e.key === 'U') {
    e.preventDefault();
    saveCurrentRating(null, null, null, false);
  }
});

fetch('/api/meta').then(r=>r.json()).then(m=>{document.getElementById('rater-badge').innerText='Rater: '+m.rater+' | '+m.batch;});
loadData();
</script>
</body>
</html>
"""


class Handler(http.server.SimpleHTTPRequestHandler):
    def _json(self, obj, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path
        if p in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
        elif p == "/api/data":
            self._json(load_data())
        elif p == "/api/meta":
            self._json({"rater": ARGS.rater, "batch": ARGS.batch})
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if urllib.parse.urlparse(self.path).path != "/api/rate":
            self.send_response(404)
            self.end_headers()
            return
        payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        data = load_data()
        for it in data["items"]:
            if it["item_id"] == payload.get("item_id"):
                it["rating"] = {"verdict": payload.get("verdict"),
                                "score_0_1": payload.get("score_0_1"),
                                "note": payload.get("note")}
                save_data(data)
                return self._json({"success": True})
        self._json({"error": "Item not found"}, 404)

    def log_message(self, *a):
        return


if __name__ == "__main__":
    with socketserver.TCPServer(("127.0.0.1", ARGS.port), Handler) as httpd:
        print(f"Labeler for rater={ARGS.rater} batch={ARGS.batch}: http://127.0.0.1:{ARGS.port}")
        httpd.serve_forever()
