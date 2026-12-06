# 板塊輪動 Screener（第一階段）

每個美股交易日收市後，自動計板塊排名同抗跌名單。電腦同手機都係開同一個網址。

第一階段有：市況橫額、5 / 10 / 20 日切換、資金流入、進攻型同防守型板塊表、板塊 RS 圖、成員明細、弱板塊入面嘅抗跌股、一撳開 TradingView、匯出 watchlist。
宏觀欄同 AI 基本面解釋係第二階段。

---

## 放上雲端（第一次設定，大約 15 分鐘）

### 1. 開 GitHub 帳戶
去 github.com 註冊（免費）。

### 2. 開 repository
- 右上角「+」→ **New repository**
- 名：例如 `sector-screener`
- 揀 **Public**（免費版 GitHub Pages 只支援公開 repo；入面只有程式同股票數據，冇私人資料）
- 撳 **Create repository**

### 3. 上載檔案
- 喺新 repo 頁面撳 **uploading an existing file**
- 將解壓後資料夾入面嘅檔案同資料夾（`config.yaml`、`run.py`、`requirements.txt`、`README.md`、`src`、`site`）拖入去
- 撳 **Commit changes**

### 4. 加每日排程檔
Mac / Windows 通常會收埋 `.github` 呢個資料夾，拖唔入去，所以要人手建立：
- 撳 **Add file → Create new file**
- 檔名打：`.github/workflows/daily.yml`
- 打開 `.github/workflows/daily.yml`（或者同一份內容嘅 `daily.yml.txt`），全部複製，貼入去
- 撳 **Commit changes**

### 5. 開權限
- **Settings → Actions → General**：最底「Workflow permissions」揀 **Read and write permissions** → Save
- **Settings → Pages**：「Source」揀 **GitHub Actions**

### 6. 跑第一次
- 撳上面 **Actions** → 左邊 **daily-screener** → **Run workflow**
- 第一次要查 Nasdaq 股票嘅行業分類，大約 20–40 分鐘；之後每日大約 5–10 分鐘
- 完成之後網址係：`https://你嘅帳戶名.github.io/sector-screener/`

### 7. 手機加到主畫面
- iPhone：Safari 開網址 → 分享 → **加至主畫面**
- Android：Chrome 開網址 → 選單 → **加到主畫面**

之後每個星期一至五，香港時間朝早大約 6:15 自動更新。程式出錯的話，GitHub 會 email 通知你。

---

## 搬返自己電腦跑

```bash
pip install -r requirements.txt
python run.py           # 真數據
python run.py --demo    # 示範數據，唔使上網
```

然後喺 `site` 資料夾開一個本機伺服器：`python -m http.server -d site 8000`，瀏覽器開 `http://localhost:8000`。

---

## 改設定

所有數字喺 `config.yaml`：股價同成交額門檻、跌市定義、前低窗口、評分權重等。喺 GitHub 網頁撳個檔 → 鉛筆圖示改 → Commit，下次計就生效。

## 檔案

| 檔案 | 做乜 |
| --- | --- |
| `run.py` | 每日主程式 |
| `config.yaml` | 全部參數 |
| `src/data.py` | 數據源（股票池、價格）。想換收費數據源，淨係改呢個 |
| `src/industries.py` | 細分行業分類同進攻 / 防守分組 |
| `src/compute.py` | 指標同評分 |
| `src/demo.py` | 虛構示範數據 |
| `site/index.html` | Dashboard 網頁 |
| `.github/workflows/daily.yml` | 雲端每日排程 |

## 要知嘅限制

- Yahoo Finance 係非官方接口，間中會改格式令程式出錯。數據層獨立寫，之後可以換收費源。
- 所有門檻同權重係起步值，未經歷史驗證。
- 冇倖存者偏差修正：股票池係今日嘅成份股。
