import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path

try:
    import openpyxl
except ImportError:
    print("請先安裝 openpyxl：pip install openpyxl")
    sys.exit(1)

EXCEL_FILE = "《我的每日單字庫》.xlsx"
OUTPUT_CSV = "words.csv"
TODAY = datetime.today().date()

INTERVAL_MAP = {
    "1天": 1, "3天": 3, "7天": 7, "15天": 15, "30天": 30,
    "1": 1, "3": 3, "7": 7, "15": 15, "30": 30,
    "完結": 30,
}

def excel_serial_to_date(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return (datetime(1899, 12, 30) + timedelta(days=int(value))).date()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        s = value.strip()
        if s in ("", "已完結", "完結"):
            return None
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                pass
        try:
            return (datetime(1899, 12, 30) + timedelta(days=int(float(s)))).date()
        except (ValueError, TypeError):
            pass
    return None

def parse_interval(value):
    if value is None:
        return 1
    s = str(value).strip()
    return INTERVAL_MAP.get(s, 1)

def parse_familiarity(value):
    try:
        v = int(float(str(value).strip()))
        return max(1, min(5, v))
    except (ValueError, TypeError):
        return 3

def parse_completed(value):
    if value is None:
        return False
    s = str(value).strip().lower()
    return s in ("true", "1", "yes", "完結", "已完結", "✓", "v")

def main():
    wb = openpyxl.load_workbook(EXCEL_FILE, data_only=True)
    ws = wb.active

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        print("Excel 檔案是空的")
        return

    header = [str(c).strip() if c else "" for c in rows[0]]
    print("Excel 欄位：", header)

    col = {}
    for i, h in enumerate(header):
        if "單字" in h or "Word" in h.lower():
            col["word"] = i
        elif "中文" in h or "Chinese" in h or "意思" in h or "Meaning" in h.lower():
            col["meaning"] = i
        elif "詞性" in h or "Part" in h or "Speech" in h.lower() or "pos" in h.lower():
            col["pos"] = i
        elif "熟悉" in h or "familiarity" in h.lower():
            col["familiarity"] = i
        elif "學習進度" in h or "Learning Progress" in h or "Progress" in h.lower():
            col["stage"] = i
        elif "複習間隔" in h or "Review Interval" in h or "Interval" in h.lower():
            col["interval"] = i
        elif "上次複習" in h or "last_reviewed" in h.lower():
            col["last_reviewed"] = i
        elif "下次複習" in h or "next_review" in h.lower():
            col["next_review"] = i
        elif "完結" in h or "completed" in h.lower():
            col["completed"] = i

    print("欄位對應：", col)

    records = []
    for row in rows[1:]:
        word_val = row[col["word"]] if "word" in col else None
        if not word_val or str(word_val).strip() == "":
            continue

        completed_raw = row[col["completed"]] if "completed" in col else False
        next_review_raw = row[col["next_review"]] if "next_review" in col else None

        completed = parse_completed(completed_raw)
        if not completed and isinstance(next_review_raw, str):
            if str(next_review_raw).strip() in ("已完結", "完結"):
                completed = True

        next_review_date = excel_serial_to_date(next_review_raw)
        last_reviewed_date = excel_serial_to_date(row[col["last_reviewed"]] if "last_reviewed" in col else None)
        interval_days = parse_interval(row[col["interval"]] if "interval" in col else None)

        records.append({
            "word": str(word_val).strip(),
            "meaning": str(row[col["meaning"]]).strip() if "meaning" in col and row[col["meaning"]] else "",
            "pos": str(row[col["pos"]]).strip() if "pos" in col and row[col["pos"]] else "",
            "familiarity": parse_familiarity(row[col["familiarity"]] if "familiarity" in col else 3),
            "stage": str(row[col["stage"]]).strip() if "stage" in col and row[col["stage"]] else "Day 1",
            "interval_days": interval_days,
            "last_reviewed": last_reviewed_date.strftime("%Y-%m-%d") if last_reviewed_date else "",
            "next_review": next_review_date.strftime("%Y-%m-%d") if next_review_date else TODAY.strftime("%Y-%m-%d"),
            "completed": completed,
        })

    # 重新計算已過期的 next_review（負數天數重新分配）
    non_completed = [r for r in records if not r["completed"]]
    days_left = []
    for r in non_completed:
        try:
            nrd = datetime.strptime(r["next_review"], "%Y-%m-%d").date()
            days_left.append((nrd - TODAY).days)
        except ValueError:
            days_left.append(0)

    negative_days = [d for d in days_left if d < 0]
    if negative_days:
        min_days = min(negative_days)  # 最大負數絕對值對應的值，如 -29
        print(f"發現 {len(negative_days)} 個已過期單字，最早過期天數：{min_days} 天，重新分配 next_review...")
        idx = 0
        for r in non_completed:
            try:
                nrd = datetime.strptime(r["next_review"], "%Y-%m-%d").date()
                d = (nrd - TODAY).days
            except ValueError:
                d = 0
            if d < 0:
                new_offset = d - min_days  # -29 → 0, -28 → 1, -1 → 28
                r["next_review"] = (TODAY + timedelta(days=new_offset)).strftime("%Y-%m-%d")
            idx += 1

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "id", "word", "meaning", "pos", "familiarity",
            "stage", "interval_days", "last_reviewed", "next_review", "completed"
        ])
        writer.writeheader()
        for i, r in enumerate(records, start=1):
            writer.writerow({
                "id": i,
                "word": r["word"],
                "meaning": r["meaning"],
                "pos": r["pos"],
                "familiarity": r["familiarity"],
                "stage": r["stage"],
                "interval_days": r["interval_days"],
                "last_reviewed": r["last_reviewed"],
                "next_review": r["next_review"],
                "completed": str(r["completed"]).lower(),
            })

    completed_count = sum(1 for r in records if r["completed"])
    print(f"\n完成！共匯入 {len(records)} 筆單字，其中 {completed_count} 筆已完結")
    print(f"輸出檔案：{OUTPUT_CSV}")

    print("\n前 5 筆預覽：")
    for r in records[:5]:
        print(f"  {r['word']} | {r['meaning']} | {r['pos']} | 熟悉度:{r['familiarity']} | 下次:{r['next_review']} | 完結:{r['completed']}")

if __name__ == "__main__":
    main()
