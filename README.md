# AI Lab（Personal Qwen）

面向个人与少量同学的技术问答与代码学习平台，遵循“先跑通功能，再测瓶颈，最后优化”的工程节奏推进，同步实践 Linux、C++、CUDA 与大模型推理原理。项目明确不纳入个人资料库 / RAG。

- **公网入口**：<https://wang-ailab.cn>（杭州 ECS + Caddy 自动 HTTPS，已完成 ICP 备案 `湘ICP备2026059213号`；2026-12-01 公网上线、2026-12-02 放开输出上限与 2026-12-04 自助注册升级均已完成实测验收）
- **本机入口**：<http://127.0.0.1:8010>（本机服务按需手动启动，不默认常驻）
- **数据边界**：本地实例（`:8010`）与 ECS 云端实例的账号、会话、图片与配置各自独立，不自动同步。仅使用云端 API 时不依赖本机开机；在公网使用本地 GPU 推理需按需启动本机模型与受限 SSH `model` 隧道。

## 核心能力

- **本地 + 云端双模式推理**：
  - 本地运行 `Qwen3.5-9B`（`Q4_K_M` + 视觉投影器 `mmproj-F16`，`llama.cpp` CUDA `sm_120a`，32K 上下文，`--predict -1`），视觉能力与上下文以运行时 `/props` 探测为准。
  - 接入通用 OpenAI 兼容 Chat Completions + SSE 云端接口（已验证 `https://api.deepseek.com` / `deepseek-flash`，关闭思考模式）；密钥仅存于后端独立文件 `cloud-credential.json`（`0600`）并与 `base_url` 绑定。
  - 本地与云端默认均**不限输出长度**（不向上游发送 `max_tokens`，由模型自然结束或服务商上限决定），同时保留按需手选具体输出上限的能力。
- **AI Lab 前端体验（Vue 3 + TypeScript + Vite）**：
  - 支持文字与单图问答（点击上传、`Ctrl+V` 粘贴、拖拽，PNG/JPEG/WebP ≤ 6 MB）、SSE 流式回答、中途停止、历史恢复、会话搜索/重命名/删除与 Markdown 导出。
  - 内置 KaTeX 数学公式渲染、DOMPurify XSS 清洗、`highlight.js` 按需懒加载代码高亮与一键复制、8 层设计令牌与浅色/深色/跟随系统三态主题（`ai-lab-theme`）、移动端抽屉与安全区适配、统一无障碍弹窗及全局快捷键（`Ctrl/⌘+K`、`Ctrl/⌘+Shift+O`、`Ctrl/⌘+/`、`Esc`）。
- **多用户隔离与名额受控自助注册**：
  - 业务库 `app.sqlite3` 与账号库 `auth.sqlite3` 分离，会话与图片严格按用户隔离，管理员亦不可在业务接口跨账号查看他人对话。
  - 支持**管理员手动建号**（强制首次改密）与**名额受控的新用户自助注册**（默认开放、初始 10 名额；SQLite `BEGIN IMMEDIATE` 原子防超发；仅计自助注册且管理员禁用不返还；未初始化管理员前严格 fail-closed；对外不泄露剩余名额；注册成功直接登录免首次改密）。
  - 登录与注册限速持久化于 SQLite，支持从可信回环反代（Caddy）提取最右侧 `X-Forwarded-For` 真实 IP；启用跨站 CSRF / 非 JSON 写入拦截、单用户单并发与全局并发上限控制；默认取消普通成员 2,048 输出截断与每日 10 次云端配额（保留 `PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS` 环境变量按需启用）。
- **容器化部署与在线备份**：
  - 杭州 ECS（2 vCPU / 2 GiB）采用 Docker Compose + Caddy 自动 HTTPS（`http://` 与 `www.wang-ailab.cn` 均 308 跳转至主站、`PERSONAL_QWEN_SECURE_COOKIES=1`、非 root UID `10001`、只读根文件系统、离线 wheelhouse 构建），并通过受限 SSH 反向隧道（含 WSL2/TUN `TCP_MAXSEG=1360` PMTU 钳位）按需连接本机 GPU。
  - 提供 SQLite 在线快照与隔离恢复校验脚本 `scripts/backup-platform.py`（SHA256、SQLite 完整性、归属与附件核验）。

## 系统架构

```text
本地模式：
浏览器 (AI Lab) → FastAPI :8010 → llama.cpp :8080 → 本地 GPU (RTX 5060 Ti)
                      ├─ SQLite / 图片
                      └─ 云端 Chat Completions API

公网 ECS 模式：
浏览器 (AI Lab) → https://wang-ailab.cn (Caddy :443 TLS / www 308) → FastAPI :18011
                                                                          ├─ SQLite / 图片 (/var/lib/personal-qwen)
                                                                          ├─ 云端 Chat Completions API
                                                                          └─ :18080 → SSH (model) → 本机 llama.cpp :8080
```

## 目录结构

| 路径 | 职责说明 |
| --- | --- |
| `backend/` | 11 个扁平 Python 模块（FastAPI 工厂、路由、流式生成、运行探测、媒体/提示词、账号/中间件/存储、云端与配置）及后端/脚本测试套件 `backend/tests/` |
| `frontend/` | Vue 3 + TypeScript + Vite 前端源码（AI Lab 界面、设计令牌、composables、组件）与 Vitest + `jsdom` 单测 |
| `scripts/` | 引擎编译、模型下载校验、共享进程控制、启停、受限 SSH 隧道（含 TCP MSS 钳位）、账号/密钥维护、在线备份、验收与基准脚本 |
| `deploy/`、`Dockerfile` | ECS 离线构建镜像、Docker Compose（私有与公网 HTTPS 覆盖配置）与 Caddyfile |
| `configs/` | `qwen3.5-9b.json` 模型参数与 SHA256、`llama-cpp.lock.json` 上游版本与 CUDA 架构锁定 |
| `labs/cuda-memory/` | 独立 CUDA 合并访存学习实验（已模块化，未接入推理引擎） |
| `docs/`、`reports/` | SDD 规格文档（`01~03-*.md`）、专题运行手册与带日期的实测验收/性能证据 |
| `GEMINI.md`、`.agents/rules/` | 项目级 SDD + TDD 工作流与全仓代码质量门禁规则 |

## 快速启动与复验

日常操作与完整首次初始化见 [启动与使用手册](docs/user-guide.md) 和 [迁移清单](docs/migration-checklist.md)。

### 本机服务启停（Windows PowerShell）

```powershell
# 启动本地模型（:8080，仅用云端 API 可跳过）与本机平台（:8010）
powershell -ExecutionPolicy Bypass -File .\scripts\start-qwen.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\start-platform.ps1

# 停止本机服务并释放端口与显存
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/stop-platform.py
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/stop-qwen.py
```

### 测试与构建复验

```bash
# 后端与脚本全量测试（WSL venv）
"$HOME/.venvs/personal-qwen/bin/python" -m pytest backend/tests -q
```

```powershell
# 前端全量测试与生产构建（Windows PowerShell）
Set-Location .\frontend
npm test
npm run build
```

## 工程规范与交付进度（SDD + TDD）

项目实行项目级 SDD + TDD 工程规范与静态质量门禁（单函数 ≤ 50 行、零空 `except: pass` / 空 `catch`、零非令牌硬编码十六进制色值）：

- **项目规则**：[GEMINI.md](GEMINI.md)、[SDD+TDD 工作流](.agents/rules/sdd-tdd-workflow.md)、[代码质量约束](.agents/rules/code-quality.md)
- **SDD 规格文档**：[01 需求规格](docs/01-requirements.md)、[02 架构设计](docs/02-architecture.md)、[03 交付路线](docs/03-roadmap.md)

| 阶段 | 范围与核心成果 | 状态 |
| --- | --- | --- |
| Phase 1（T01–T06） | 后端拆分为 11 个扁平模块（兼容既有 API、SQLite 与 `Dockerfile` 扁平拷贝），消除静默吞异常并建立 AST 门禁 | 已完成 |
| Phase 2 & 2B（T07–T14z） | 建立 Vitest + `jsdom` 测试体系，重构 `api.ts`/composables/组件；完成 **AI Lab** 改版、设计令牌、深色模式、代码高亮复制、粘贴/拖拽图片、统一弹窗与全局快捷键 | 已完成 |
| Phase 3 & 4（T15–T24） | 抽取 `scripts/process_control.py`、拆分超长脚本与 `labs/cuda-memory/access.cu` 主函数、补齐 `__main__` 守卫与严格模式门禁 | 已完成 |
| Phase 5（T25–T29，FR-8） | 上线 `https://wang-ailab.cn` 自动 HTTPS 与 `www` 308 跳转、登录页/侧边栏展示 `湘ICP备2026059213号`、修复 WSL2/TUN `TCP_MAXSEG=1360` 隧道黑洞 | 已完成 |
| Phase 6（T30–T34，FR-9） | 取消本地（`--predict -1`）与云端默认 `max_tokens` 限制及普通成员 2,048 截断/默认每日配额，前端默认不限并支持手选上限 | 已完成 |
| Phase 7（T35–T40，FR-10） | 开放初始 10 名额原子自助注册、可信回环反代真实 IP 限速、管理员后台名额管控面板，并完成 ECS 备份与公网实测发布 | 已完成 |

**最新全仓实测复验（2026-12-04）**：

- 后端与脚本（WSL `pytest backend/tests -q`）：**77 passed**（含旧库无损迁移、并发原子零超发、反代右侧 `X-Forwarded-For` IP 限速、CSRF、脚本导入/严格模式与 AST 质量门禁）
- 前端（`npm test && npm run build`）：**22 文件 / 71 passed**；`vue-tsc --noEmit && vite build` 退出码 0（主 JS gzip `159.98 kB` + 懒加载 `highlight` `27.10 kB`，CSS `15.34 kB`）
- CUDA 编译：`labs/cuda-memory/access.cu` 通过 WSL `nvcc -O3 -std=c++17 -arch=sm_120a -lineinfo` 零错误零告警校验
- ECS 线上实测证据：`reports/ecs-public-https-launch.json`、`reports/ecs-registration-launch.json`、`reports/ecs-backup-verification.json`、`reports/ecs-platform-smoke.json`

## 性能基线与 CUDA / Nsight 实测

以下均为历史实测记录（未修改 `third_party/llama.cpp` 源码，不宣称模型加速），详情与复现命令见 [性能与学习记录](docs/performance-learning.md)：

- **推理基线（`scripts/benchmark-inference.py`，单 slot、RTX 5060 Ti 16 GiB）**：输入 `256 / 2048 / 8192` tokens、生成 `128` tokens 时，首段可见文字中位数 `117.8 / 645.8 / 2477.4 ms`，逐 token 生成约 `58.4～60.8 tokens/s`（`reports/inference-baseline.json`）；重复相同 2K 前缀开启引擎缓存后首段文字由约 `634 ms` 降至 `49 ms`（`reports/prefix-cache-experiment.json`）。
- **CUDA 合并访存小实验（`labs/cuda-memory/access.cu`）**：相邻访问（`stride=1`）有效带宽 `370.71 GB/s`，跨步访问（`stride=32`）`12.91 GB/s`；`ncu 2026.2.1` 硬件计数器实测 `stride=32` 真实 DRAM 流量放大 **`13.1×`**（`272.4 MB` → `3,556.8 MB`，`reports/profiling-status.json`）。
- **`Qwen3.5-9B` 引擎算子剖析（2026-12-02，`nsys 2026.1.3` + `ncu 2026.2.1`）**：
  - **Prefill（`pp2048`，`2998.91 tokens/s`）**：`mul_mat_q` 占 **82.1%**（DRAM 峰值利用率仅 `12.06%`、L2 命中率 `89.21%`、SM `50.46%`），属于计算与片上复用主导。
  - **Decode（`tg128`，`61.20 tokens/s`，展开 CUDA Graph 节点）**：`mul_mat_vec_q` 占 **90.1%**，Top-1 `Q4_K` 算子持续带宽约 **418 GB/s**（**DRAM 峰值利用率 93.43%**，SM 仅 `46.41%`），实锤为**显存带宽受限**（`reports/engine-profiling.json`）。
  - **工程结论**：手改已压榨至 93.4% 显存带宽的 `mmvq` 微内核收益空间极低，后续优化应聚焦减少每 token 权重读取或提升前缀复用（如投机解码、长对话缓存策略），并先补齐真实多轮场景评测。

## 文档索引

| 文档 | 内容 |
| --- | --- |
| [PROGRESS.md](PROGRESS.md) | 项目总体进度、环境实况、接口清单与交接摘要 |
| [启动与使用手册](docs/user-guide.md) | 日常服务启停、界面功能速查、快捷键与排障 |
| [平台说明](docs/platform.md) | 架构、构建方式、数据位置与系统边界 |
| [登录与权限](docs/accounts.md) | 管理员建号、10 名额自助注册、会话安全与限速规则 |
| [云端模型说明](docs/cloud-models.md) | 通用 Chat Completions 接入、密钥管理与兼容边界 |
| [ECS 部署说明](docs/ecs-deployment.md) | 杭州 ECS 容器化、公网 HTTPS、受限 SSH 隧道与在线备份 |
| [模型部署](docs/qwen3.5-9b.md) / [本地推理引擎](docs/local-runtime.md) | `Qwen3.5-9B` 权重校验、`llama.cpp` CUDA 编译与参数 |
| [性能与学习记录](docs/performance-learning.md) | 推理基准、`llama.cpp` 源码阅读路径、CUDA 实验与 Nsight 实测 |
| [迁移清单](docs/migration-checklist.md) | 新机器迁移与源码外资产清单（模型、venv、密钥、wheelhouse） |

## 已知边界与后续计划

1. **公网合规收尾**：`https://wang-ailab.cn` ICP 备案与 HTTPS 已上线，**公安联网备案**待后续办理；管理员可按需运行交互式 `scripts/check-ecs-platform.py` 留存完整登录态公网冒烟报告。
2. **真实场景评测**：扩展基准脚本覆盖连续追问、会话切换、缓存失效、长输出与双用户并发，记录排队、首字延迟、生成速度、显存与质量。
3. **可恢复运维**：在 `scripts/backup-platform.py` 基础上补充定时任务、保留策略、经成本核对的异机灾备及完整整库回滚演练。
4. **后续迭代**：新功能（如“重新生成回答 / 编辑已发送消息”）与推理系统级优化方向均按 SDD + TDD 单独立项推进；保持历史测试与实测口径严谨，不虚报在线状态或加速结论。
