# eMPF Employer MCP（香港僱主強積金全周期合規助手與 MCP 工具）

**繁體中文** | [English](./README.en.md) | [简体中文](./README.zh-Hans.md)

[![Tests](https://github.com/solver-peterson/empf-employer-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/solver-peterson/empf-employer-mcp/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-brightgreen.svg)](#快速開始)

開源、**本機私隱優先、零第三方依賴**的香港僱主強積金（MPF）**全周期合規工具與 MCP Server**——全面覆蓋**新員工登記**、**五種法定供款制度試算**、**員工離職與 2025 年 5 月 1 日取消對沖判斷**、**積金易批量上載（Bulk Upload）CSV 檢核與範本映射**、**鎖定官方來源的離線僱主知識庫**，以及**每月自動法例巡檢機制**。

> **誠實範圍與免責聲明**：本專案為獨立開源工具，與積金局（MPFA）、勞工處或積金易平台有限公司無任何官方從屬或背書關係。本工具**完全在本機離線運作、刻意不設員工個人資料資料庫**，**不會**連接任何 eMPF API、**不會**逆向 `portal.empf.org.hk` 私有介面，亦**不會**繞過智方便（iAM Smart）或 OTP。所有計算與條文說明均附官方出處網址與核實日期，僅供參考，最終申報與付款一律由獲授權人親自於 `portal.empf.org.hk` 覆核確認。

---

## 三種接入方式（依您的使用場景選擇）

| 方式 | 適合對象 | 特色與更新控制 |
|---|---|---|
| **方式 A：雲端一條網址（Remote Streamable HTTP）** | 一般老闆／HR 想零安裝問 MPF 規則、計供款、查入職／離職死線與手動填表對照 | **最簡單！** 貼網址即用；由維護者統一即時更新法規。**僅開放 7 個零 PII 工具 + 12 份知識庫**（嚴禁上載 CSV，零私隱風險）。<br>• 線上試算網站：[`https://empf.mywealth.work/`](https://empf.mywealth.work/)<br>• 公開 Remote MCP 端點：`https://empf.mywealth.work/mcp/employer`（直連香港區 Cloud Run 鏡像：`https://empf-employer-mcp-910834253091.asia-east2.run.app/mcp/employer`）<br>• 亦可自行用 [`Dockerfile`](./Dockerfile) 部署至 Google Cloud Run，或用 [`api/mcp.py`](./api/mcp.py) 部署至 Vercel（無頭 JSON API；若設環境變數 `EMPF_WEB_DIR` 亦可選配託管自訂靜態頁）。 |
| **方式 B：本機一行 `uvx`（推薦給需對數 CSV 的 HR）** | 需本機檢核薪資 CSV 與映射積金易範本 | 免 `git clone`，設定檔用 [`mcp_config.uvx.example.json`](./mcp_config.uvx.example.json)（`uvx empf-employer-mcp@latest mcp`），每次啟動自動拉取 PyPI 最新版，且 **100% 在本機執行、零私隱外洩**（附超過 180 日法例時效提醒）。 |
| **方式 C：本機 `git clone`** | 開發者或完全離線環境 | 複製下方 Prompt 交給 AI 工具自動 clone 並接上 [`mcp_config.example.json`](./mcp_config.example.json)。 |

---

## 一鍵交給 AI 執行（不會寫程式的老闆／HR 直接複製）

### 步驟 1：複製以下 Prompt 貼給您的 AI 工具（Claude Code / Cursor / Codex / OpenCode / Antigravity）自動安裝接入

```text
請幫我安裝並設定開源香港強積金工具 https://github.com/solver-peterson/empf-employer-mcp ：
1. 將倉庫 clone 到我本機（此專案僅需 Python 3.9+，零第三方套件依賴）。
2. 執行 `python3 -m unittest discover -s tests -p 'test_*.py'` 確認環境正常。
3. 幫我把本專案的本機 MCP Server（`python3 <repo路徑>/scripts/mcp_server.py`）加入我目前的 AI 工具設定中，並說明需要重啟哪個程式生效。
4. 設定完成後，請提醒我所有真實員工薪資 CSV 只留在本機，切勿直接貼上員工姓名、HKID 或個別月薪到對話框。
```

### 步驟 2：接好後，直接用自然語言問 AI（常用 Prompt 範例）

- **查法規（幾時要供／幾時豁免）**：
  > 「我公司新請了一位員工，2026-01-16 入職，最遲幾號前要幫他登記強積金？2026-02 要不要扣僱員供款？」
- **多制度試算（月薪／自僱／飲食建造臨時工）**：
  > 「幫我用 `calculate_mpf` 試算：(1) 月薪 $20,000、2026-01-16 入職在 2026-02 要供多少？(2) 自僱人士年入息 $400,000 一年要供多少？(3) 飲食業行業計劃臨時工 5 個工作日賺 $5,000 要供多少？」
- **本機核對公司薪資 CSV（零私隱外洩）**：
  > 「幫我用本機 MCP 檢查 `~/Desktop/2026-12_payroll.csv` 的 `2026-12` 強積金供款，請保持預設匿名摘要模式，告訴我總額、供款日以及哪幾行有什麼錯誤碼。」
- **員工離職與 2025/05/01 取消對沖檢查**：
  > 「有位 2022-01-01 入職的員工於 2026-12-20 離職，最遲幾號前要向積金易申報？尾糧內的代通知金和遣散費要計入有關入息嗎？取消強積金對沖對他有什麼影響？」
- **對接公司從積金易下載的空白官方範本**：
  > 「我從 portal.empf.org.hk 下載了空白範本 `~/Documents/mpf/blank.csv`，請幫我只讀取表頭列（不讀資料列），並在本機草擬一份映射設定檔 `~/Documents/mpf/profile.local.json`。」

---

## 支援之強積金受託人、計劃類別及明確不支援清單

截至 **2026 年 4 月 30 日**，**全港全部 12 家強積金受託人已全數接入積金易平台**（涵蓋 HSBC、恒生、宏利、友邦、永明、中銀保誠、銀聯 BCT／原信安、東亞、富達、海通等），因此本工具不限受託人品牌，而是依**計劃與僱員類別**清楚區分：

| 類別 | 是否支援 | 適用計算模式／說明 |
|---|---|---|
| **集成信託計劃（Master Trust）— 一般月薪僱員**（全職／兼職） | ✅ **支援** | `regular_monthly`（`$7,100`/`$30,000`/`5%`/`$1,500` 上限、60 日登記、30 日免供期、CSV 檢核與範本映射） |
| **集成信託計劃 — 非月薪一般僱員**（週薪／雙週薪／日薪） | ✅ **支援** | `regular_non_monthly`（每日 `$280`/`$1,000` × 糧期日數、`5%`） |
| **自僱人士（獨資東主／合夥人）** | ✅ **支援** | `self_employed_monthly` 及 `self_employed_yearly`（年計 `$85,200`/`$360,000`/`$18,000` 上限） |
| **行業計劃（BCT／BEA 飲食及建造業臨時僱員）** | ✅ **支援試算與指引** | `casual_industry`（MPFA 官方 9 級日薪供款表 `$10`–`$50`、支援非日薪按工作天數均攤、入職首日起供款無 30 日免供期） |
| **職業退休計劃（ORSO）** | ❌ **明確不支援** | 屬獨立條例體系，不在積金易平台範圍內（工具會自動提示不適用） |
| **自動登入 `portal.empf.org.hk`／代繳款** | ❌ **刻意不做** | 所有上載、登記、離職申報與付款一律由獲授權人員親自確認 |

---

## 全周期核心功能（`v0.7.0`）

1. **新員工登記檢核（`check_new_hire_enrolment`）**：自動路由適用制度、判斷年齡（18–64 歲）／少於 60 日／家傭／**海外簽證不超過 13 個月或已參與海外退休計劃**豁免與 ORSO 排除、計算 **60 日法定登記截止日倒數**（`on_track` / `due_soon` / `overdue`）、首個供款期 **60 日寬限截止日**（以第 60 日所在曆月之翌月 10 日計算，遇星期六日或香港公眾假期順延）與 30 日免供期曆月判斷。
2. **五種法定制度與實戰進階計算（`calculate_mpf`）**：純 `Decimal` 覆蓋月薪一般僱員、非月薪按日數、自僱按月／按年、行業計劃臨時僱員日薪表；並支援**有關入息細項拆解**（區分計入項目與代通知金／遣散費／長服金排除項目）、**自願性供款（`ERVC`/`EEVC` 定額或無上限百分比＋利得稅 15% 上限提示）**、**香港政府憲報 2025–2027 年公眾假期順延**及**遲交 5% 法定附加費試算**（嚴格僅按強制性供款計算，不含自願性供款）。全部 **13 項本機工具**均提供 MCP `outputSchema` 與 `structuredContent`。
3. **積金易手動填表對照（`get_portal_entry_guide` / `portal-guide` CLI）**：專為約 1–15 名員工之中小企而設，將計算結果直接對應至已核實之 `empf.org.hk` 公開導覽路徑（`管理供款 › 提交供款資料／查閱供款期 › 未結算供款`、`管理僱員 › 加入新僱員`、`管理僱員 › 終止僱員受僱`），並標明首 30 日免供期 `EEMC` 須留空（切勿填寫 `0`）。
4. **員工離職與取消對沖檢查（`check_employee_termination`）**：計算離職申報死線（一般僱員為翌月 10 日；未滿 60 日一般僱員標示 `under_60_days_exempt` 豁免；行業計劃臨時工維持首日起計且無須通知積金易）、列出尾糧排除項目（代通知金、遣散費、長服金），附勞工處官方「計得掂」EasyCal 計算機與資助計劃連結（不取代官方計算機），並依 **2025 年 5 月 1 日轉制日**自動分類轉制前／轉制前後分段／轉制後不可用 ERMC 對沖。
5. **本機薪資 CSV 檢核與積金易範本映射**：支援靈活香港 HR 表頭別名、自願性供款（`ERVC`/`EEVC`）、僅讀空白範本表頭、草擬 `.local.json` 設定檔、原子寫入與白名單嚴格去敏（零 PII 送出至雲端 AI）。
6. **12 份鎖定官方來源之離線知識庫（MCP Tools + Resources）**：支援繁中／簡中／英文／粵語日常問法（如「幾時要供」、「老闆董事袍金」、「飲食臨時工」、「取消對沖」、「代通知金」），並支援透過 `EMPF_EXTRA_KNOWLEDGE_DIR` 掛載公司本機私用 HR 規則。
7. **長期法例定期監測（`.github/workflows/regulatory-watch.yml`）**：每月 1 日自動檢查 [`references/regulatory_watchlist.json`](./references/regulatory_watchlist.json) 所列的 MPFA、勞工處及香港電子版法例（第 485 及 57 章）公開頁面；偵測到關鍵法定數字異動或超過 90 天未人工複核時**自動開立 GitHub Issue（絕不自動改寫法規程式碼）**。

---

## 快速開始

只需 **Python 3.9+**，**零第三方套件依賴**：

```bash
# 1. 新員工 60 日登記死線與資格檢查
python3 -m empf_employer enrol-check --start-date 2026-01-16 --as-of-date 2026-03-10 --period 2026-02

# 2. 五種法定制度試算
python3 -m empf_employer calc --income 20000 --start-date 2026-01-16 --period 2026-02
python3 -m empf_employer calc --income 400000 --regime self_employed_yearly
python3 -m empf_employer calc --income 5000 --regime casual_industry --working-days 5
python3 -m empf_employer calc --income 9000 --regime regular_non_monthly --wage-period-days 7

# 3. 員工離職申報死線與 2025/05/01 取消對沖分段判斷
python3 -m empf_employer termination-check --start-date 2022-01-01 --termination-date 2026-12-20

# 4. 查詢鎖定官方來源的離線僱主知識庫
python3 -m empf_employer ask "老闆 董事袍金 自僱"
python3 -m empf_employer guides --id supported-schemes-and-scope

# 5. 本機檢核薪資 CSV 並預演範本映射（輸出匿名摘要）
python3 -m empf_employer validate --input examples/sample_payroll_aliases.csv --period 2026-12
python3 -m empf_employer map \
  --input examples/sample_payroll_aliases.csv \
  --profile examples/sample_mapping_profile.json \
  --template examples/sample_target_template.csv \
  --period 2026-12 \
  --dry-run

# 6. 啟動零依賴 JSON-RPC 2.0 stdio MCP Server（13 個本機工具 + 12 份 Resources）
python3 -m empf_employer.mcp_server

# 7. 執行完整離線測試與監測清單審計
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 scripts/regulatory_watch.py --offline-audit
```

---

## MCP 能力清單（`v0.7.0`）

可參考 [mcp_config.example.json](./mcp_config.example.json) 接入 Claude Desktop、Cursor、OpenCode、Codex 或 Antigravity（雲端 Remote HTTP 端點僅開放 7 項無狀態零 PII 工具）：

| MCP 工具 | 生命週期階段 | 雲端 Remote 可用 | 私隱與安全保障 |
|---|---|---|---|
| `check_new_hire_enrolment` | 新員工登記（60 日死線、年齡／海外簽證 13 個月豁免、制度路由） | ✅ | 無狀態、不儲存 PII |
| `calculate_mpf` | 供款試算（5 種制度、有關入息拆解、自願性供款、2025–2027 假期順延、5% 遲交附加費） | ✅ | 無狀態、附官方條文連結 |
| `check_employee_termination` | 員工離職（申報死線、未滿 60 日豁免、2025/05/01 取消對沖、勞工處 EasyCal 連結） | ✅ | 無狀態 |
| `get_portal_entry_guide` | 積金易手動填表對照（路徑指引、`EEMC` 留空警示、全場景 `structuredContent`） | ✅ | 無狀態、附官方連結 |
| `validate_payroll_csv` | 每月薪資 CSV 檢核（香港 HR 表頭別名、自願性供款、曆法日期） | 僅本機 | 預設白名單匿名摘要 |
| `export_normalized_payroll_csv` | 匯出驗證通過的中繼 CSV | 僅本機 | 原子寫入、拒絕覆寫、匿名回傳 |
| `inspect_template_headers` | 偵測本機空白 CSV 範本表頭 | 僅本機 | 絕不讀取資料列或前置列 |
| `draft_mapping_profile` | 自動草擬本機 `.local.json` 映射設定檔 | 僅本機 | 僅讀表頭、須人工覆核 |
| `validate_mapping_profile` | 驗證映射設定檔與範本表頭一致 | 僅本機 | 不觸碰薪資資料 |
| `export_mapped_template_csv` | 輸出對齊目標範本的 CSV（支援 `dry_run`） | 僅本機 | 原子寫入、零 PII 與零靜態值外洩 |
| `list_employer_guides` / `get_employer_guide` / `search_employer_knowledge` | 12 份鎖定官方來源之離線知識庫（支援 `EMPF_EXTRA_KNOWLEDGE_DIR`） | ✅ | 完全離線、附 `last_verified` 與官方網址 |

全部知識卡片同時透過標準 MCP Resources（`resources/list`、`resources/read`，URI 為 `empf://guides/<guide_id>`）提供。

## 授權

[MIT License](./LICENSE)
