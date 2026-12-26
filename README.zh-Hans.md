# eMPF Employer MCP（香港雇主强积金全周期合规助手与 MCP 工具）

[繁體中文](./README.md) | [English](./README.en.md) | **简体中文**

[![Tests](https://github.com/solver-peterson/empf-employer-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/solver-peterson/empf-employer-mcp/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-brightgreen.svg)](#快速开始)

开源、**本地隐私优先、零第三方依赖**的香港雇主强积金（MPF）**全周期合规工具与 MCP Server**——全面覆盖**新员工登记**、**五种法定供款制度试算**、**员工离职与 2025 年 5 月 1 日取消对冲判断**、**积金易批量上传（Bulk Upload）CSV 校验与模板映射**、**锁定官方来源的离线雇主知识库**，以及**每月自动法例巡检机制**。

> **诚实范围与免责声明**：本项目为独立开源工具，与积金局（MPFA）、劳工处或积金易平台有限公司无任何官方从属或背书关系。本工具**完全在本地离线运行、刻意不设员工个人资料数据库**，**不会**连接任何 eMPF API、**不会**逆向 `portal.empf.org.hk` 私有接口，亦**不会**绕过智方便（iAM Smart）或 OTP。所有计算与条文说明均附官方出处网址与核实日期，仅供参考，最终申报与付款一律由获授权人亲自在 `portal.empf.org.hk` 复核确认。

---

## 三种接入方式（按使用场景选择）

| 方式 | 适合对象 | 特色与更新控制 |
|---|---|---|
| **方式 A：云端一条网址（Remote Streamable HTTP）** | 一般老板／HR 想零安装查 MPF 法规、算供款、查入职／离职截止日与手动填表对照 | **最简单！** 贴网址即用；由维护者统一实时更新法规。**仅开放 7 个零 PII 工具 + 12 份知识库**（严禁上传 CSV，零隐私风险）。<br>• 在线试算网站：[`https://empf.mywealth.work/`](https://empf.mywealth.work/)<br>• 公开 Remote MCP 端点：`https://empf.mywealth.work/mcp/employer`（直连香港区 Cloud Run 镜像：`https://empf-employer-mcp-910834253091.asia-east2.run.app/mcp/employer`）<br>• 亦可自行用 [`Dockerfile`](./Dockerfile) 部署至 Google Cloud Run，或用 [`api/mcp.py`](./api/mcp.py) 部署至 Vercel（无头 JSON API；如需托管自定义静态页面可设置环境变量 `EMPF_WEB_DIR`）。 |
| **方式 B：本地一行 `uvx`（推荐给需对数 CSV 的 HR）** | 需本地校验薪资 CSV 与映射积金易模板 | 免 `git clone`，配置文件用 [`mcp_config.uvx.example.json`](./mcp_config.uvx.example.json)（`uvx empf-employer-mcp@latest mcp`），每次启动自动拉取 PyPI 最新版，且 **100% 在本地运行、零隐私外泄**（附超过 180 天法例时效提醒）。 |
| **方式 C：本地 `git clone`** | 开发者或完全离线环境 | 复制下方 Prompt 交给 AI 工具自动 clone 并接入 [`mcp_config.example.json`](./mcp_config.example.json)。 |

---

## 一键交给 AI 执行（不会写代码的老板／HR 直接复制）

### 步骤 1：复制以下 Prompt 贴给您的 AI 工具（Claude Code / Cursor / Codex / OpenCode / Antigravity）自动安装接入

```text
请帮我安装并配置开源香港强积金工具 https://github.com/solver-peterson/empf-employer-mcp ：
1. 将仓库 clone 到我本地（仅需 Python 3.9+，零第三方依赖）。
2. 运行 `python3 -m unittest discover -s tests -p 'test_*.py'` 确认环境正常。
3. 帮我把本项目的本地 MCP Server（`python3 <repo路径>/scripts/mcp_server.py`）加入我当前的 AI 工具配置中，并说明是否需要重启软件生效。
4. 配置完成后，请提醒我所有真实员工薪资 CSV 仅保存在本地，切勿直接粘贴员工姓名、HKID 或个人月薪到对话框。
```

### 步骤 2：接好后，直接用自然语言问 AI（常用 Prompt 示例）

- **查法规（新入职 60 日登记与免供期）**：
  > 「我公司新招了一名员工，2026-01-16 入职，最晚几号前要帮他登记强积金？2026-02 要不要扣雇员供款？」
- **多制度试算（月薪／自雇／饮食建造临时工）**：
  > 「帮我用 `calculate_mpf` 试算：(1) 月薪 $20,000、2026-01-16 入职在 2026-02 要供多少？(2) 自雇人士年入息 $400,000 一年要供多少？(3) 饮食业行业计划临时工 5 个工作日赚 $5,000 要供多少？」
- **本地核对薪资 CSV（零隐私外泄）**：
  > 「帮我用本地 MCP 检查 `~/Desktop/2026-12_payroll.csv` 的 `2026-12` 强积金供款，保持默认匿名摘要模式，告诉我总额、供款日以及哪几行有什么错误码。」
- **员工离职与 2025/05/01 取消对冲检查**：
  > 「有位 2022-01-01 入职的员工于 2026-12-20 离职，最晚几号前要向积金易申报？尾粮中的代通知金和遣散费要计入有关入息吗？取消强积金对冲对他有什么影响？」
- **对接空白官方模板**：
  > 「我从 portal.empf.org.hk 下载了空白模板 `~/Documents/mpf/blank.csv`，请帮我只读取表头行（不读数据行），并在本地草拟一份映射配置文件 `~/Documents/mpf/profile.local.json`。」

---

## 支持的强积金受托人、计划类别及明确不支持清单

截至 **2026 年 4 月 30 日**，**全港全部 12 家强积金受托人已全数接入积金易平台**（涵盖 HSBC、恒生、宏利、友邦、永明、中银保诚、银联 BCT／原信安、东亚、富达、海通等），因此本工具不限受托人品牌，而是按**计划与雇员类别**清晰区分：

| 类别 | 是否支持 | 适用计算模式／说明 |
|---|---|---|
| **集成信托计划（Master Trust）— 一般月薪雇员**（全职／兼职） | ✅ **支持** | `regular_monthly`（`$7,100`/`$30,000`/`5%`/`$1,500` 上限、60 日登记、30 日免供期、CSV 校验与模板映射） |
| **集成信托计划 — 非月薪一般雇员**（周薪／双周薪／日薪） | ✅ **支持** | `regular_non_monthly`（每日 `$280`/`$1,000` × 粮期日数、`5%`） |
| **自雇人士（独资东主／合伙人）** | ✅ **支持** | `self_employed_monthly` 及 `self_employed_yearly`（年计 `$85,200`/`$360,000`/`$18,000` 上限） |
| **行业计划（BCT／BEA 饮食及建造业临时雇员）** | ✅ **支持试算与指引** | `casual_industry`（MPFA 官方 9 级日薪供款表 `$10`–`$50`、支持非日薪按工作天数均摊、入职首日起供款无 30 日免供期） |
| **职业退休计划（ORSO）** | ❌ **明确不支持** | 属独立条例体系，不在积金易平台范围内（工具会自动提示不适用） |
| **自动登录 `portal.empf.org.hk`／代缴款** | ❌ **刻意不做** | 所有上传、登记、离职申报与付款一律由获授权人员亲自确认 |

---

## 快速开始

只需 **Python 3.9+**，**零第三方依赖**：

```bash
# 1. 新员工 60 日登记截止日与资格检查
python3 -m empf_employer enrol-check --start-date 2026-01-16 --as-of-date 2026-03-10 --period 2026-02

# 2. 五种法定制度试算与积金易手动填表对照（v0.7.0，支持 ERVC/EEVC + 15% 利得税上限、5% 迟交附加费、60 日宽限与 2025–2027 假期顺延，13 项工具均支持 outputSchema / structuredContent）
python3 -m empf_employer calc --income 20000 --start-date 2026-01-16 --period 2026-02
python3 -m empf_employer portal-guide --scenario monthly_contribution --income 20000 --start-date 2026-01-16 --period 2026-02
python3 -m empf_employer calc --income 400000 --regime self_employed_yearly
python3 -m empf_employer calc --income 5000 --regime casual_industry --working-days 5
python3 -m empf_employer calc --income 9000 --regime regular_non_monthly --wage-period-days 7

# 3. 员工离职申报截止日（含未满 60 日豁免）、2025/05/01 取消对冲分段判断与劳工处 EasyCal 官方计算器链接
python3 -m empf_employer termination-check --start-date 2022-01-01 --termination-date 2026-12-20

# 4. 查询锁定官方来源的离线雇主知识库
python3 -m empf_employer ask "老板 董事袍金 自雇"
python3 -m empf_employer guides --id supported-schemes-and-scope

# 5. 本地校验薪资 CSV 并预演模板映射（输出匿名摘要）
python3 -m empf_employer validate --input examples/sample_payroll_aliases.csv --period 2026-12
python3 -m empf_employer map \
  --input examples/sample_payroll_aliases.csv \
  --profile examples/sample_mapping_profile.json \
  --template examples/sample_target_template.csv \
  --period 2026-12 \
  --dry-run

# 6. 启动零依赖 JSON-RPC 2.0 stdio MCP Server（13 个本地工具 + 12 份 Resources）
python3 -m empf_employer.mcp_server

# 7. 运行完整离线测试与监测清单审计
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 scripts/regulatory_watch.py --offline-audit
```

## 开源协议

[MIT License](./LICENSE)
