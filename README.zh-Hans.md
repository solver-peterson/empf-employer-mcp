# eMPF Employer Payroll MCP（积金易雇主薪酬校验、知识库与模板映射工具）

[English](./README.md) | [繁體中文](./README.zh-Hant.md) | **简体中文**

[![Tests](https://github.com/pppan2003/empf-employer-payroll-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/pppan2003/empf-employer-payroll-mcp/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-brightgreen.svg)](#快速开始)

开源、**本地隐私优先、零第三方依赖**的香港强积金（MPF）薪酬校验引擎、内置雇主／HR 知识库、可扩展 CSV 模板映射工具及 MCP Server，专为**官方积金易平台（`portal.empf.org.hk`）批量上传（Bulk Upload）前段准备**而设计。

> **诚实范围与免责声明**：本项目为独立开源工具，与积金局（MPFA）或积金易平台有限公司无任何官方从属或背书关系。本工具**完全在本地离线运行**，协助雇主查阅强积金法规、自动核对月薪供款并生成对应模板的 CSV，再由雇主亲自登录官方平台上传。本项目**不会**连接任何 eMPF API、**不会**逆向 `portal.empf.org.hk` 私有接口、**不会**绕过智方便（iAM Smart）或 OTP，亦**不会**建立任何存储员工个人资料的数据库。

---

## 本项目为香港雇主与 HR 解决什么问题？

1. **内置离线「香港雇主／HR 强积金知识库」（MCP Tools + MCP Resources）**
   - 老板与 HR 可直接用**简体中文、繁体中文、英文或粤语日常用语**向 AI 提问（例如「什么时候要供、什么时候不用供？」、「新入职 30 日免供期怎么算？」、「月薪少于 $7,100 是否不用供？」、「每月几号交、迟交罚多少？」、「错误码 `ER_CONTRIBUTION_MISMATCH` 怎么修？」）。
   - 全部指引仅基于公开 MPFA（`mpfa.org.hk`）与 eMPF（`empf.org.hk`）规则编写，离线可用，不猜测私有字段。
2. **精确本地法定校验（`Decimal`、`ROUND_HALF_UP`）**
   - 自动核对 `$7,100` / `$30,000` 门槛、`5%` 供款率、`$1,500` 上限、真实日历日期、入职／离职交叉校验、新入职 30 日免供期日历月判断、可选自愿性供款（`ERVC`/`EEVC`）、灵活香港 HR 表头别名及 CSV 公式注入预警。
3. **无员工数据库 ＋ 白名单严格脱敏**
   - 刻意采用**无状态设计（不建立员工数据库）**，所有薪资文件仅保存在公司本地。
   - 提供给 AI 助手的校验摘要仅含汇总金额、笔数、供款日提醒与错误码：**零员工编号、零姓名、零 HKID、零个人薪酬、零静态雇主账户值**。
4. **可扩展 CSV 模板映射工具（支持官方批量上传）**
   - 仅读取用户本地下载的空白 CSV 模板表头（绝不读取数据行），自动草拟待人工复核的本地 `.local.json` 映射配置文件，验证对齐后原子写入对应格式 CSV（支持日期格式、金额千分位、免供期 `EEMC` 留空及 `dry_run` 预演）。
   - 最终复核、上传与付款一律由获授权人员亲自登录 `portal.empf.org.hk` 完成。

---

## 快速开始

只需 **Python 3.9+**，**零第三方依赖**：

```bash
# 1. 查询内置离线雇主／HR 强积金知识库
python3 -m empf_payroll ask "什么时候要供 免供期 60日"
python3 -m empf_payroll guides --id new-hire-60-and-30-days

# 2. 精确计算月薪法定强积金（支持新入职 30 日免供期日历月判断）
python3 -m empf_payroll calc --income 20000 --start-date 2026-01-16 --period 2026-02

# 3. 本地校验薪资 CSV（支持灵活表头别名；默认输出匿名摘要）
python3 -m empf_payroll validate \
  --input examples/sample_payroll_aliases.csv \
  --period 2026-12

# 4. 检测本地空白目标模板表头（仅读表头行，绝不读取数据行）
python3 -m empf_payroll inspect-template \
  --template examples/sample_target_template.csv

# 5. 依空白模板自动草拟本地映射配置文件（供人工复核，请存放在 repo 外）
python3 -m empf_payroll draft-profile \
  --template examples/sample_target_template.csv \
  --name my-local-empf-profile \
  --output /tmp/my_profile.local.json

# 6. 校验并映射输出对应模板格式的 CSV（支持 --dry-run；拒绝覆盖源文件）
python3 -m empf_payroll map \
  --input examples/sample_payroll_aliases.csv \
  --profile examples/sample_mapping_profile.json \
  --template examples/sample_target_template.csv \
  --period 2026-12 \
  --output /tmp/mapped_2026-12.csv

# 7. 启动零依赖 JSON-RPC 2.0 stdio MCP Server
python3 -m empf_payroll.mcp_server
# 亦向下兼容原有脚本入口：python3 scripts/mcp_server.py

# 8. 运行完整离线单元测试
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

---

## MCP 能力清单（`v0.3.0`）

可参考 [mcp_config.example.json](./mcp_config.example.json) 接入 Claude Desktop、Cursor、OpenCode、Codex 或 Antigravity：

| MCP 工具 | 用途 | 隐私与安全保障 |
|---|---|---|
| `list_employer_guides` | 列出所有离线雇主／HR 强积金与积金易教学指南 | 离线公开规则 |
| `get_employer_guide` | 依 `guide_id` 读取完整指南全文 | 离线公开规则 |
| `search_employer_knowledge` | 以简中／繁中／英文／粤语词汇检索强积金知识库 | 离线公开规则 |
| `calculate_mpf` | `Decimal` 法定供款计算（可选 30 日免供期日历月判断） | 无状态、不存储数据 |
| `validate_payroll_csv` | 本地校验薪资 CSV（支持表头别名与自愿性供款） | 默认白名单匿名摘要 |
| `export_normalized_payroll_csv` | 校验零错误时原子写入标准化中间 CSV | 拒绝覆盖源文件、仅返回匿名摘要 |
| `inspect_template_headers` | 检测本地空白 CSV 模板表头 | 绝不读取或返回任何数据行与前置行内容 |
| `draft_mapping_profile` | 依空白模板表头自动生成映射配置文件草稿 | 仅读表头、标明须人工确认 |
| `validate_mapping_profile` | 预检本地映射配置文件与模板表头是否一致 | 不触碰任何薪资数据 |
| `export_mapped_template_csv` | 校验＋转换输出对应目标模板 CSV（支持 `dry_run`） | 原子写入、拒绝覆盖、零 PII 与零静态值泄露 |

此外亦通过标准 MCP Resources（`resources/list`、`resources/read`）暴露全部 7 份指南（`empf://guides/<guide_id>`）。

## 开源协议

[MIT License](./LICENSE)
