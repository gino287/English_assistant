# 英文單字複習系統

間隔複習法（1/3/7/15/30 天）+ Gmail 每日提醒的本地 Web App。

---

## 檔案結構

```
英文助理/
├── app.py               # Flask 後端（API 伺服器）
├── index.html           # 前端（單一 HTML 檔案）
├── daily_reminder.py    # Gmail 每日提醒腳本
├── migrate.py           # Excel → CSV 匯入工具
├── words.csv            # 單字資料（自動產生）
├── .env                 # Gmail 設定（勿上傳至 Git）
└── 《我的每日單字庫》.xlsx  # 原始 Excel（匯入後可備存）
```

---

## 快速啟動

### 1. 安裝套件

```bash
pip install flask flask-cors openpyxl python-dotenv
```

### 2. 匯入 Excel（首次使用）

```bash
python migrate.py
```

執行後會產生 `words.csv`，可用記事本或 Excel 確認內容正確。

### 3. 啟動伺服器

```bash
python app.py
```

瀏覽器開啟 → **http://localhost:5000**

---

## 功能說明

### 首頁 Dashboard
- 顯示今日到期單字數、總單字數、已完結數
- **開始今日複習** — 進入逐字複習流程
- **新增單字** — 手動加入新單字
- **複製今日單字清單** — 複製格式化清單，方便貼到 Gemini 生成情境故事
- 單字總覽表格（可搜尋、可點欄位排序）

### 今日複習
- 每天最多顯示 10 個到期單字，優先處理最久未複習的
- 每張卡顯示：單字、詞性、中文意思、目前熟悉度
- 點選 1–5 分後自動更新，計算下次複習日期

| 分數 | 說明 | 下次間隔 |
|------|------|----------|
| 1–2 | 幾乎不記得 | 重置為 1 天 |
| 3 | 勉強記得 | 維持現有間隔 |
| 4 | 清楚記得 | 升一級 |
| 5 | 非常熟悉 | 升一級，30 天時標記完結 |

複習間隔序列：**1 → 3 → 7 → 15 → 30 天**

### 新增單字
- 填入單字、中文意思、詞性，送出即加入 CSV
- 預設熟悉度 3、間隔 1 天、今天開始複習

---

## Gmail 每日提醒設定

### Step 1：開啟 Gmail 兩步驟驗證

1. 前往 [Google 帳號安全性](https://myaccount.google.com/security)
2. 開啟「**兩步驟驗證**」

### Step 2：產生應用程式密碼

1. 在 Google 帳號搜尋「**應用程式密碼**」
2. 應用程式名稱輸入 `英文單字提醒`，點「建立」
3. 複製產生的 **16 碼密碼**（格式：`xxxx xxxx xxxx xxxx`）

### Step 3：填寫 .env

開啟 `.env` 檔案，填入：

```
SENDER_EMAIL=你的gmail@gmail.com
SENDER_APP_PASSWORD=xxxx xxxx xxxx xxxx
RECIPIENT_EMAIL=你的gmail@gmail.com
```

> 收件人可以是同一個帳號，也可以是其他 email。

### Step 4：手動測試寄信

```bash
python daily_reminder.py
```

收到信件即設定完成。

---

## Windows 工作排程器（每天早上 8:00 自動寄信）

### 方法一：圖形介面設定

1. 開始功能表搜尋「**工作排程器**」並開啟
2. 右側點「**建立基本工作**」
3. 填寫名稱：`英文單字每日提醒`，點下一步
4. 觸發程序：選「**每天**」，時間設為 `08:00:00`
5. 動作：選「**啟動程式**」
6. 填入以下內容：
   - **程式或指令碼**：`python`（若找不到，填完整路徑，見下方說明）
   - **新增引數**：`daily_reminder.py`
   - **起始位置**：`C:\Users\苦瓜\Desktop\claude\英文助理`
7. 點「完成」
8. 在工作清單右鍵該工作 → 「**執行**」，確認是否成功寄信

### 取得 Python 完整路徑

```bash
where python
```

通常是 `C:\conda\python.exe` 或 `C:\Users\<帳號>\AppData\Local\Programs\Python\Python3x\python.exe`

### 方法二：指令一鍵建立排程

以**系統管理員**身分開啟 PowerShell，執行：

```powershell
$action = New-ScheduledTaskAction `
    -Execute "python" `
    -Argument "daily_reminder.py" `
    -WorkingDirectory "C:\Users\苦瓜\Desktop\claude\英文助理"

$trigger = New-ScheduledTaskTrigger -Daily -At "08:00"

Register-ScheduledTask `
    -TaskName "英文單字每日提醒" `
    -Action $action `
    -Trigger $trigger `
    -RunLevel Highest `
    -Force
```

---

## 注意事項

- `words.csv` 是所有資料的唯一來源，請定期備份
- `.env` 含有密碼，不要上傳到 GitHub 或分享給他人
- 伺服器（`app.py`）需要保持執行中，瀏覽器才能開啟 http://localhost:5000
- 排程寄信時電腦需要開機，且 `words.csv` 路徑要正確
