# eMPF Employer Payroll MCP（積金易僱主薪酬檢核、知識庫與模板映射工具）

[English](./README.md) | **繁體中文** | [简体中文](./README.zh-Hans.md)

[![Tests](https://github.com/pppan2003/empf-employer-payroll-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/pppan2003/empf-employer-payroll-mcp/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-brightgreen.svg)](#快速開始)

開源、**本機私隱優先、零第三方依賴**的香港強積金（MPF）薪酬檢核引擎、內建僱主／HR 知識庫、可擴充 CSV 模板映射工具及 MCP Server，專為**官方積金易平台（`portal.empf.org.hk`）批量上載（Bulk Upload）前段準備**而設計。

> **誠實範圍與免責聲明**：本專案為獨立開源工具，與積金局（MPFA）或積金易平台有限公司無任何官方從屬或背書關係。本工具**完全在本機離線運作**，協助僱主查閱強積金法規、自動核對月薪供款並產出對應範本的 CSV，再由僱主親自登入官方平台上載。本專案**不會**連接任何 eMPF API、**不會**逆向 `portal.empf.org.hk` 私有介面、**不會**繞過智方便（iAM Smart）或 OTP，亦**不會**建立任何儲存員工個人資料的資料庫。

---

## 本專案為香港僱主與 HR 解決什麼問題？

1. **內建離線「香港僱主／HR 強積金知識庫」（MCP Tools + MCP Resources）**
   - 老闆與 HR 可直接用**繁體中文、簡體中文、英文或香港日常口語**（例如「幾時要供？幾時唔使供？」、「新入職 30 日免供期點計？」、「月薪少過 $7,100 係咪唔使供？」、「每個月幾號交？遲交罰幾多？」、「錯誤碼 `ER_CONTRIBUTION_MISMATCH` 點處理？」）向 AI 發問。
   - 全部指引僅根據公開 MPFA（`mpfa.org.hk`）及 eMPF（`empf.org.hk`）規則編寫，離線運作，不猜測私有欄位。
2. **精確本機法定檢核（`Decimal`、`ROUND_HALF_UP`）**
   - 自動核對 `$7,100` / `$30,000` 門檻、`5%` 供款率、`$1,500` 上限、真實曆法日期、入職／離職交叉檢核、新入職 30 日免供期曆月判斷、選填自願性供款（`ERVC`/`EEVC`）、靈活香港 HR 表頭別名（`Staff No`、`Relevant Income (HKD)`、`ERMC`、`EEMC` 等）及 CSV 公式注入預警。
3. **無員工資料庫 ＋ 白名單嚴格去敏（符合私隱條例精神）**
   - 刻意採**無狀態設計（不建立員工資料庫）**，所有薪資檔案只留於公司本機。
   - 交予 AI 助手的檢核摘要僅含彙總金額、筆數、供款日提醒及錯誤碼：**零員工編號、零姓名、零 HKID、零個別薪酬、零靜態僱主帳戶值**。
4. **可擴充 CSV 模板映射工具（支援官方批量上載）**
   - 僅讀取用戶本機下載之空白 CSV 範本表頭（絕不讀取資料列），自動草擬待人工覆核的本機 `.local.json` 映射設定檔，驗證對齊後原子寫入對應格式 CSV（支援日期格式、金額千分位、免供期 `EEMC` 留空及 `dry_run` 預演）。
   - 最終覆核、上載與付款一律由獲授權人員親自登入 `portal.empf.org.hk` 完成。

---

## 快速開始

只需 **Python 3.9+**，**零第三方套件依賴**：

```bash
# 1. 查詢內建離線僱主／HR 強積金知識庫
python3 -m empf_payroll ask "幾時要供 唔使供 60日"
python3 -m empf_payroll guides --id new-hire-60-and-30-days

# 2. 精確計算月薪法定強積金（支援新入職 30 日免供期曆月判斷）
python3 -m empf_payroll calc --income 20000 --start-date 2026-01-16 --period 2026-02

# 3. 本機檢核薪資 CSV（支援靈活表頭別名；預設輸出匿名摘要）
python3 -m empf_payroll validate \
  --input examples/sample_payroll_aliases.csv \
  --period 2026-12

# 4. 偵測本機空白目標範本表頭（僅讀表頭列，絕不讀取資料列）
python3 -m empf_payroll inspect-template \
  --template examples/sample_target_template.csv

# 5. 依空白範本自動草擬本機映射設定檔（供人工覆核，請存於 repo 外）
python3 -m empf_payroll draft-profile \
  --template examples/sample_target_template.csv \
  --name my-local-empf-profile \
  --output /tmp/my_profile.local.json

# 6. 檢核並映射輸出對應範本格式之 CSV（支援 --dry-run；拒絕覆寫來源檔）
python3 -m empf_payroll map \
  --input examples/sample_payroll_aliases.csv \
  --profile examples/sample_mapping_profile.json \
  --template examples/sample_target_template.csv \
  --period 2026-12 \
  --output /tmp/mapped_2026-12.csv

# 7. 啟動零依賴 JSON-RPC 2.0 stdio MCP Server
python3 -m empf_payroll.mcp_server
# 亦向下相容原有腳本入口：python3 scripts/mcp_server.py

# 8. 執行完整離線單元測試
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

---

## MCP 能力清單（`v0.3.0`）

可參考 [mcp_config.example.json](./mcp_config.example.json) 接入 Claude Desktop、Cursor、OpenCode、Codex 或 Antigravity：

| MCP 工具 | 用途 | 私隱與安全保障 |
|---|---|---|
| `list_employer_guides` | 列出所有離線僱主／HR 強積金與積金易教學指南 | 離線公開規則 |
| `get_employer_guide` | 依 `guide_id` 讀取完整指南全文 | 離線公開規則 |
| `search_employer_knowledge` | 以繁中／簡中／英文／粵語詞彙檢索強積金知識庫 | 離線公開規則 |
| `calculate_mpf` | `Decimal` 法定供款計算（可選 30 日免供期曆月判斷） | 無狀態、不儲存資料 |
| `validate_payroll_csv` | 本機檢核薪資 CSV（支援表頭別名與自願性供款） | 預設白名單匿名摘要 |
| `export_normalized_payroll_csv` | 檢核零錯誤時原子寫入標準化中繼 CSV | 拒絕覆寫來源檔、僅回傳匿名摘要 |
| `inspect_template_headers` | 偵測本機空白 CSV 範本表頭 | 絕不讀取或回傳任何資料列與前置列內容 |
| `draft_mapping_profile` | 依空白範本表頭自動產生映射設定檔草稿 | 僅讀表頭、標明須人工確認 |
| `validate_mapping_profile` | 預檢本機映射設定檔與範本表頭是否一致 | 不觸碰任何薪資資料 |
| `export_mapped_template_csv` | 檢核＋轉換輸出對應目標範本 CSV（支援 `dry_run`） | 原子寫入、拒絕覆寫、零 PII 與零靜態值外洩 |

此外亦透過標準 MCP Resources（`resources/list`、`resources/read`）暴露全部 7 份指南（`empf://guides/<guide_id>`）。

## 授權

[MIT License](./LICENSE)
