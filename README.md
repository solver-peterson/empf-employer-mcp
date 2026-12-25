# eMPF Employer Payroll MCP (`empf-employer-payroll-mcp`)

開源、**本機私隱優先**的 AI Agent Skill 與檢核工具，協助香港僱主、HR 團隊及薪酬系統開發者透過**官方合規渠道**把 MPF 僱主工作流連接至現行 AI 工具（Claude Code、Codex、OpenCode、Cursor、Antigravity）。

> **重要聲明**：本專案為獨立開源工具，與強制性公積金計劃管理局（MPFA）或積金易平台有限公司（eMPF Platform Company Limited）無任何官方從屬或背書關係。本專案**不會**逆向私有 API、**不會**繞過智方便（iAM Smart）或 OTP，亦**不會**散佈任何受限的官方技術規格文件。

## 為什麼需要這個專案？

目前 GitHub 上尚無公開的 eMPF 僱主 AI Skill／本地檢核工具。香港中小企僱主如果直接把員工薪資 CSV 貼給雲端 AI，會有嚴重的私隱（HKID／薪酬）外洩風險；而官方 Direct API 又需要正式申請規格書與通過沙盒認證測試。

本專案採取務實的兩階段設計：

1. **立即可用（Bulk Upload 路線，中小企首選）**
   - 本機執行純 Python 標準庫腳本 [scripts/mpf_validator.py](./scripts/mpf_validator.py)，以 `Decimal` 精確計算及檢核每月僱主／僱員強制性供款。
   - 支援 `--anonymize-summary`，**只輸出彙總統計與錯誤碼**（零姓名、零 HKID、零個別薪資），可安全交給任何 AI 工具協助除錯。
   - 匯出清理後的標準 CSV，再對應回從官方平台下載的最新 **Simplified Template** 上傳。
2. **企業／軟件商路線（Official API 整合指引）**
   - 完整整理 MPFA / eMPF 官方技術規格書申請、Payroll Sandbox 註冊及強制 API 整合測試流程，見 [references/official-channels.md](./references/official-channels.md)。

## 快速開始

只需 Python 3.9+，**零第三方套件依賴**：

```bash
# 1. 以虛構範例測試本機檢核（只輸出匿名摘要，安全給 AI 讀）
python3 scripts/mpf_validator.py validate \
  --input examples/sample_payroll.csv \
  --period 2026-12 \
  --anonymize-summary

# 2. 產出經檢核並補齊法定供款欄位的本機工作檔
python3 scripts/mpf_validator.py validate \
  --input examples/sample_payroll.csv \
  --period 2026-12 \
  --emit-normalized /tmp/checked_2026-12.csv \
  --anonymize-summary

# 3. 啟動零依賴 MCP Server（供 Claude Desktop / Cursor / OpenCode / Codex 接入）
python3 scripts/mcp_server.py
# 設定範例見 mcp_config.example.json

# 4. 執行離線單元測試（含 validator 與 MCP server）
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

## 檔案結構

```text
empf-employer-payroll-mcp/
├── SKILL.md                        # AI Agent Skill 入口（相容 Claude Code / Codex / OpenCode / Antigravity）
├── README.md                       # 專案說明
├── LICENSE                         # MIT
├── references/
│   ├── official-channels.md        # 官方 API 與 Bulk Upload 渠道、申請網址與合規邊界
│   └── mpf-rules.md                # 香港 MPF 法定計算規則與邊界提醒（$7,100 / $30,000 / 供款日）
├── mcp_config.example.json         # Claude Desktop / Cursor 等 MCP 客戶端設定範例
├── scripts/
│   ├── mpf_validator.py            # 本機零依賴 Decimal 檢核器與匿名摘要工具
│   └── mcp_server.py               # 本機零依賴 MCP Server（JSON-RPC 2.0 stdio）
├── examples/
│   └── sample_payroll.csv          # 純虛構測試資料
└── tests/
    ├── test_mpf_validator.py       # 檢核器單元測試
    └── test_mcp_server.py          # MCP Server 單元測試
```

## 私隱與合規承諾

- 所有員工明細**預設只留在本機**。
- 提交任何變更至 Git 前，請確認未包含真實員工 CSV、官方受限技術規格書、OAuth 金鑰或 Sandbox 憑證。
- 上傳檔案、提交供款結算書及付款動作**一律須由獲授權人員在官方 eMPF 平台親手覆核確認**。

## 授權

[MIT License](./LICENSE)
