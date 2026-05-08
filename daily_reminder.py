import csv
import os
import smtplib
import sys
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-dotenv"])
    from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
CSV_FILE = BASE_DIR / "words.csv"
ENV_FILE = BASE_DIR / ".env"


def load_config():
    load_dotenv(ENV_FILE)
    sender = os.getenv("SENDER_EMAIL", "").strip()
    password = os.getenv("SENDER_APP_PASSWORD", "").strip()
    recipient = os.getenv("RECIPIENT_EMAIL", "").strip()

    if not sender or not password or not recipient:
        print("錯誤：請先填寫 .env 檔案中的 SENDER_EMAIL、SENDER_APP_PASSWORD、RECIPIENT_EMAIL")
        sys.exit(1)
    if "your_gmail" in sender:
        print("錯誤：.env 還未設定，請填入真實的 Gmail 帳號與 App Password")
        sys.exit(1)
    return sender, password, recipient


def get_due_words(limit=10):
    if not CSV_FILE.exists():
        print(f"找不到 {CSV_FILE}，請先執行 migrate.py")
        sys.exit(1)

    today = datetime.today().strftime("%Y-%m-%d")
    due = []
    with open(CSV_FILE, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["completed"] == "false" and row["next_review"] <= today:
                due.append(row)

    due.sort(key=lambda r: r["next_review"])
    return due[:limit]


def build_email(sender, recipient, due_words):
    n = len(due_words)
    today_fmt = datetime.today().strftime("%Y/%m/%d")

    subject = f"📚 今天有 {n} 個單字等你複習（{today_fmt}）"

    # 純文字版本
    lines_plain = [f"今天有 {n} 個單字到期，趕快去複習吧！\n"]
    for i, w in enumerate(due_words, 1):
        lines_plain.append(f"  {i:2}. {w['word']}  —  {w['meaning']}")
    lines_plain.append(f"\n前往複習：http://localhost:5000")
    plain_body = "\n".join(lines_plain)

    # HTML 版本
    rows_html = "".join(
        f"<tr><td style='padding:8px 16px;font-size:1.05rem;font-weight:600'>{w['word']}</td>"
        f"<td style='padding:8px 16px;color:#555'>{w['meaning']}</td>"
        f"<td style='padding:8px 16px;color:#888;font-size:.85rem'>{w['pos']}</td></tr>"
        for w in due_words
    )
    html_body = f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',sans-serif;background:#f5f7fa;margin:0;padding:24px">
  <div style="max-width:520px;margin:0 auto;background:#fff;border-radius:12px;border:1px solid #e2e8f0;overflow:hidden">
    <div style="background:#4f6ef7;padding:24px 28px">
      <h1 style="color:#fff;margin:0;font-size:1.3rem">📚 今天有 {n} 個單字等你複習</h1>
      <p style="color:#c7d2fe;margin:6px 0 0;font-size:.9rem">{today_fmt}</p>
    </div>
    <div style="padding:24px 28px">
      <table style="width:100%;border-collapse:collapse">
        <thead>
          <tr style="border-bottom:2px solid #e2e8f0">
            <th style="padding:8px 16px;text-align:left;color:#64748b;font-size:.8rem">單字</th>
            <th style="padding:8px 16px;text-align:left;color:#64748b;font-size:.8rem">中文意思</th>
            <th style="padding:8px 16px;text-align:left;color:#64748b;font-size:.8rem">詞性</th>
          </tr>
        </thead>
        <tbody>
          {rows_html}
        </tbody>
      </table>
      <div style="margin-top:24px;text-align:center">
        <a href="http://localhost:5000"
           style="display:inline-block;background:#4f6ef7;color:#fff;padding:12px 28px;
                  border-radius:8px;text-decoration:none;font-weight:600;font-size:.95rem">
          開始複習 →
        </a>
      </div>
    </div>
    <div style="background:#f8faff;padding:12px 28px;border-top:1px solid #e2e8f0;
                font-size:.78rem;color:#94a3b8;text-align:center">
      英文單字複習系統 · http://localhost:5000
    </div>
  </div>
</body>
</html>"""

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    msg.attach(MIMEText(plain_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    return msg


def send_email(sender, password, recipient, msg):
    print(f"連線到 Gmail SMTP…")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(sender, password)
        smtp.sendmail(sender, recipient, msg.as_string())
    print(f"✅ 郵件已寄出！收件人：{recipient}")


def main():
    sender, password, recipient = load_config()
    due_words = get_due_words()

    if not due_words:
        print("今天沒有到期單字，不寄信。")
        return

    print(f"找到 {len(due_words)} 個到期單字：")
    for w in due_words:
        print(f"  {w['word']} — {w['meaning']}")

    msg = build_email(sender, recipient, due_words)
    send_email(sender, password, recipient, msg)


if __name__ == "__main__":
    main()
