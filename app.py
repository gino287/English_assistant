import csv
import os
from datetime import datetime, timedelta
from pathlib import Path

try:
    from flask import Flask, jsonify, request, send_from_directory
    from flask_cors import CORS
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "flask", "flask-cors"])
    from flask import Flask, jsonify, request, send_from_directory
    from flask_cors import CORS

app = Flask(__name__, static_folder=".")
CORS(app)

CSV_FILE = Path(__file__).parent / "words.csv"
INTERVALS = [1, 3, 7, 15, 30]

# ── CSV helpers ──────────────────────────────────────────────────────────────

def read_words():
    if not CSV_FILE.exists():
        return []
    with open(CSV_FILE, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def write_words(words):
    fieldnames = ["id", "word", "meaning", "pos", "familiarity",
                  "stage", "interval_days", "last_reviewed", "next_review", "completed"]
    with open(CSV_FILE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(words)

def today_str():
    return datetime.today().strftime("%Y-%m-%d")

def shift_interval(current_days, steps):
    """從目前間隔移動 steps 級（正數升級、負數降級），回傳 (new_interval, completed)。"""
    try:
        idx = INTERVALS.index(int(current_days))
    except ValueError:
        idx = 0
    new_idx = idx + steps
    if new_idx >= len(INTERVALS):
        return INTERVALS[-1], True   # 超過 30 天 → 完結
    if new_idx < 0:
        new_idx = 0
    return INTERVALS[new_idx], False

def apply_review(word, score):
    score = int(score)
    today = datetime.today().date()
    interval = int(word["interval_days"])

    # Day 0：初次學習，固定排到明天（Day 1），不套用打分規則
    if word.get("stage") == "Day 0":
        word["familiarity"] = score
        word["stage"] = "Day 1"
        word["interval_days"] = 1
        word["last_reviewed"] = today.strftime("%Y-%m-%d")
        word["next_review"] = (today + timedelta(days=1)).strftime("%Y-%m-%d")
        return word

    if score == 1:
        new_interval, completed = 1, False
    elif score == 2:
        new_interval, completed = shift_interval(interval, -1)
    elif score == 3:
        new_interval, completed = interval, False
    elif score == 4:
        new_interval, completed = shift_interval(interval, +1)
    else:  # score == 5
        new_interval, completed = shift_interval(interval, +2)

    word["familiarity"] = score
    word["interval_days"] = new_interval
    word["last_reviewed"] = today.strftime("%Y-%m-%d")
    if completed:
        word["completed"] = "true"
        word["next_review"] = today.strftime("%Y-%m-%d")
    else:
        word["next_review"] = (today + timedelta(days=new_interval)).strftime("%Y-%m-%d")
    return word

def get_due_words(words, limit=10):
    today = today_str()
    due = [w for w in words if w["completed"] == "false" and w["next_review"] <= today]
    due.sort(key=lambda w: w["next_review"])  # 越早過期越優先
    return due[:limit]

# ── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory(".", "index.html")

@app.route("/api/stats")
def stats():
    words = read_words()
    today = today_str()
    total = len(words)
    completed = sum(1 for w in words if w["completed"] == "true")
    due_count = len(get_due_words(words))
    return jsonify({
        "total": total,
        "completed": completed,
        "due_today": due_count,
    })

@app.route("/api/today")
def today_words():
    words = read_words()
    due = get_due_words(words)
    result = []
    for w in due:
        result.append({
            "id": w["id"],
            "word": w["word"],
            "meaning": w["meaning"],
            "pos": w["pos"],
            "familiarity": int(w["familiarity"]),
            "stage": w["stage"],
            "interval_days": int(w["interval_days"]),
            "next_review": w["next_review"],
        })
    return jsonify(result)

@app.route("/api/today/copy")
def today_copy():
    words = read_words()
    due = get_due_words(words)
    lines = [f"{w['word']} — {w['meaning']}（熟悉度 {w['familiarity']}，間隔 {w['interval_days']} 天）" for w in due]
    return jsonify({"text": "\n".join(lines)})

@app.route("/api/review/<word_id>", methods=["POST"])
def review(word_id):
    data = request.get_json()
    score = data.get("score")
    if score is None or not (1 <= int(score) <= 5):
        return jsonify({"error": "score must be 1–5"}), 400

    words = read_words()
    updated = False
    for w in words:
        if w["id"] == word_id:
            apply_review(w, score)
            updated = True
            break

    if not updated:
        return jsonify({"error": "word not found"}), 404

    write_words(words)
    target = next(w for w in words if w["id"] == word_id)
    return jsonify({
        "id": target["id"],
        "word": target["word"],
        "next_review": target["next_review"],
        "interval_days": target["interval_days"],
        "completed": target["completed"],
    })

@app.route("/api/words")
def all_words():
    words = read_words()
    result = []
    for w in words:
        result.append({
            "id": w["id"],
            "word": w["word"],
            "meaning": w["meaning"],
            "pos": w["pos"],
            "familiarity": int(w["familiarity"]),
            "stage": w["stage"],
            "interval_days": int(w["interval_days"]),
            "last_reviewed": w["last_reviewed"],
            "next_review": w["next_review"],
            "completed": w["completed"] == "true",
        })
    return jsonify(result)

@app.route("/api/words", methods=["POST"])
def add_word():
    data = request.get_json()
    word_text = (data.get("word") or "").strip()
    meaning = (data.get("meaning") or "").strip()
    pos = (data.get("pos") or "").strip()

    if not word_text:
        return jsonify({"error": "word is required"}), 400

    words = read_words()
    new_id = str(max((int(w["id"]) for w in words), default=0) + 1)

    new_word = {
        "id": new_id,
        "word": word_text,
        "meaning": meaning,
        "pos": pos,
        "familiarity": 3,
        "stage": "Day 0",
        "interval_days": 1,
        "last_reviewed": "",
        "next_review": today_str(),
        "completed": "false",
    }
    words.append(new_word)
    write_words(words)
    return jsonify(new_word), 201

if __name__ == "__main__":
    if not CSV_FILE.exists():
        print(f"找不到 {CSV_FILE}，請先執行 migrate.py")
    else:
        print("啟動伺服器：http://localhost:5000")
        app.run(debug=True, port=5000, use_reloader=False)
