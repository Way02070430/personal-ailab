# 01 需求规格说明书（SDD + TDD 规范化与全仓代码整理）

> 状态：待用户 Review 确认  
> 适用项目：`personal-qwen`  
> 参考既有专题文档（全部保留，不删除）：`README.md`、`PROGRESS.md`、`docs/platform.md`、`docs/accounts.md`、`docs/cloud-models.md`、`docs/ecs-deployment.md`、`docs/qwen3.5-9b.md`、`docs/local-runtime.md`、`docs/migration-checklist.md`、`docs/performance-learning.md`

---

## 1. 背景与目标

`personal-qwen` 已跑通本地 Qwen3.5-9B（`llama.cpp` CUDA）与云端通用 Chat Completions API 双模式聊天、账号隔离、ECS 容器化部署、在线备份与 CUDA 合并访存学习实验。但在前期快速验证阶段，部分源码积累了超长函数、职责混杂、静默吞异常、压缩样式表及前端/脚本测试覆盖不足等问题。

本次需求的目标是：
1. 建立项目级 SDD + TDD 规则体系（根目录 `GEMINI.md` + `.agents/rules/*.md`），让后续所有演进自动受规范约束。
2. 在**严格保持既有外部 API 契约、SQLite 表结构、脚本 CLI 入口及运行行为零破坏**的前提下，对全仓代码（`backend/`、`frontend/`、`scripts/`、`labs/cuda-memory/`）进行系统性结构整理与测试补强。

---

## 2. 范围界定

### 2.1 纳入范围（In-Scope）
- **项目规则与规格文档**：`GEMINI.md`、`.agents/rules/sdd-tdd-workflow.md`、`.agents/rules/code-quality.md`、`docs/01-requirements.md`、`docs/02-architecture.md`、`docs/03-roadmap.md`。
- **后端代码与测试**：`backend/` 全部 Python 源码与 `backend/tests/` 测试套件。
- **前端代码、样式与测试**：`frontend/src/`、`frontend/tests/` 及前端测试框架配置（已确认允许引入 Vitest，具体依赖清单与理由将在 `docs/02-architecture.md` 提交确认）。
- **运维与验证脚本**：`scripts/` 下全部 Python、Bash（`.sh`）与 PowerShell（`.ps1`）脚本及新增脚本单测。
- **CUDA 学习实验**：`labs/cuda-memory/access.cu`（保持与 `scripts/run-cuda-memory.sh` 及既有 JSON 输出兼容）。

### 2.2 排除范围（Out-of-Scope）
- 新增未审批的业务功能（如公网 ICP 备案号前端展示、RAG 文档检索、多用户压测扩展、llama.cpp/GGML 内核改动）。
- 修改 `third_party/llama.cpp/` 上游仓库或 `models/` 权重文件。
- 删除既有 `docs/*.md` 专题文档、`PROGRESS.md` 或 `reports/` 历史验收报告。

---

## 3. 存量系统功能基线（零回归红线）

所有代码整理完成后，以下既有能力必须保持 100% 行为兼容：

| 领域 | 必须保持的既有功能基线 |
| --- | --- |
| 账号与权限 | Cookie 鉴权（`qwen_session`）、登录限速、强制首次改密、退出登录、账号禁用、管理员邀请成员与成员列表；无公开注册 |
| 本地与云端对话 | 会话增删改查、个人会话/图片隔离、文字/单图（PNG/JPEG/WebP ≤ 6MB）提问、SSE 流式输出、中途停止、刷新历史恢复、Markdown 与 KaTeX 公式渲染、DOMPurify XSS 过滤 |
| 云端模型配置与配额 | HTTPS 校验（本机回环允许 HTTP）、独立后端密钥文件绑定 `base_url`、`/api/cloud/test` 连接测试、普通成员每日 10 次（UTC）及最大 2,048 输出预算限制 |
| 并发与运行状态 | 单会话互斥生成、全局最大活动请求限制（默认 2）、本地运行能力以 `/props` 为准 |
| 运维与实验脚本 | 既有启停、打包、备份校验、基准测试、验收脚本的文件路径、命令行参数与退出语义；CUDA 实验全量正确性校验与 JSON 输出字段 |

---

## 4. 功能需求列表（代码治理与规范化）

### FR-1 项目规则同步（已完成基线，随本文一并复核）
- 根目录 `GEMINI.md` 记录项目上下文、技术栈、WSL/npm 测试入口、核心文档索引、安全/数据红线与经验沉淀区。
- `.agents/rules/sdd-tdd-workflow.md` 定义 SDD 三阶段审批纪律、TDD Red-Green-Refactor 铁律与防作弊红线。
- `.agents/rules/code-quality.md` 定义全仓 4 个模块的代码质量标准（函数 ≤ 50 行、禁止空 `try/catch`、禁幻觉依赖等）。

### FR-2 后端结构整理与错误处理治理（`backend/`）
- **FR-2.1 拆分 `backend/app.py`**：将当前 444 行的 `app.py`（含 332 行 `create_app`、162 行 `chat`、95 行 `run_generation`）按职责拆分为清晰模块（如图片处理/提示词构建、模型运行时与云端探测、流式对话服务、HTTP 路由注册），所有函数 ≤ 50 行。
- **FR-2.2 消除后端静默吞异常**：替换 `backend/app.py` L217 处的空 `except (httpx.HTTPError, KeyError, ValueError): pass`，使用 `logging` 记录明确告警日志后再降级返回 `online=False`。
- **FR-2.3 拆分 `backend/auth.py`**：将当前 305 行混合在一起的 SQLite 账号存储、密码/限速逻辑、鉴权路由与 ASGI 中间件（`__call__` 51 行）拆分清晰，所有函数 ≤ 50 行。
- **FR-2.4 保持入口兼容**：继续导出 `backend.app:app` 与 `create_app(settings=None, transport=None, cloud_transport=None)`，确保 `uvicorn backend.app:app`、ECS Dockerfile 与既有测试无缝运行。
- **FR-2.5 补齐单元测试**：在现有 33 项 `pytest` 用例全部通过基础上，为拆分后的核心服务函数、异常日志降级路径及边界条件补充单元测试。

### FR-3 前端结构整理、样式格式化与测试体系建设（`frontend/`）
- **FR-3.1 建立 Vitest 单元测试体系**：引入 Vitest（及必要的轻量测试辅助库，具体清单在 `docs/02-architecture.md` 审批），迁移 `frontend/tests/math.test.ts` 并补充覆盖：
  - `src/api.ts`：HTTP 错误响应解析（数组/字符串/非 JSON）、401 派发 `qwen-session-expired` 事件、SSE 分片解析、`done`/`error` 终止与异常断连报错。
  - `src/markdown.ts`：Markdown + KaTeX 渲染、DOMPurify 禁用高危标签（`img`/`iframe`/`style`/`form` 等）与 LRU/定长缓存行为。
  - 拆分后的前端状态组合函数（composables）与关键组件交互行为。
- **FR-3.2 拆分 `frontend/src/App.vue`**：将当前 414 行单文件聚合逻辑拆分为职责清晰的状态组合函数与子组件，消除 L233 处的静默 `catch`，确保每个函数 ≤ 50 行。
- **FR-3.3 格式化可读样式表**：将压缩为 20 行的 `frontend/src/style.css`（28.8 KB）与压缩为 1 行的 `frontend/src/auth.css`（2.1 KB）还原为标准多行可读 CSS，不改变任何有效样式声明与视觉表现。
- **FR-3.4 类型与构建门禁**：`vue-tsc --noEmit` 与 `vite build` 零错误通过，新增/重构 TypeScript 代码避免滥用 `any`。

### FR-4 运维与验证脚本整理（`scripts/`）
- **FR-4.1 拆分超长 Python 函数**：将 `scripts/backup-platform.py`（`main` 51 行）与 `scripts/benchmark-inference.py`（`main` 118 行）拆分为单函数 ≤ 50 行的结构化函数。
- **FR-4.2 补齐入口保护与消除重复代码**：
  - 为存在顶层直接执行逻辑的 Python 脚本（`check-*.py`、`configure-cloud-key.py`、`manage-accounts.py`、`package-ecs.py`、`preview-accounts.py`、`stop-*.py`）补充 `main()` 与 `if __name__ == "__main__":` 入口保护，使其可安全导入而不产生副作用。
  - 抽取 `stop-platform.py`、`stop-qwen.py`、`stop-ecs-links.py` 中重复的 PID 校验与优雅停止逻辑到共享辅助模块，并为该辅助模块及备份/停止关键逻辑编写单元测试。
- **FR-4.3 审查 Shell 与 PowerShell 脚本**：确保所有 `.sh` 脚本启用 `set -euo pipefail`、所有 `.ps1` 脚本启用 `$ErrorActionPreference = 'Stop'`，排查静默错误吞咽，且保持文件名、参数与 ECS/本机调用方式不变。

### FR-5 CUDA 实验代码整理（`labs/cuda-memory/`）
- **FR-5.1 拆分 `access.cu` 主函数**：将当前 68 行的 `main()` 拆分为显存预检、测试数据初始化、单轮采样与全元素校验、JSON 统计输出等独立函数，所有函数 ≤ 50 行。
- **FR-5.2 保持实验语义与输出不变**：保留 `DeviceBuffer` / `Event` RAII 封装、每次 `cudaGetLastError()` 检查、交替顺序 7 轮采样、全元素验证及原有 JSON 字段结构。

### FR-6 既有文档保护与交叉引用
- 保留 `docs/` 下全部既有 8 篇专题文档及根目录 `PROGRESS.md` 不删除；仅在需要处补充指向 SDD 文档或新测试命令的参考链接，不篡改历史实测记录。

---

## 5. 非功能需求（NFR）

1. **NFR-1 向后兼容性**：对外 REST API 路径/方法/字段、SSE 事件格式、`app.sqlite3` / `auth.sqlite3` 表结构、Dockerfile 与 `deploy/compose*.yaml` 启动命令零破坏变更。
2. **NFR-2 代码质量度量**：治理范围内的 Python、TypeScript（`.ts` 及 `.vue` `<script>`）、CUDA C++ 函数体长度全部 ≤ 50 行；零空 `except: pass` / 空 `catch {}`。
3. **NFR-3 依赖治理**：后端运行时依赖 `backend/requirements.txt` 与 `requirements-runtime.lock.txt` **不新增第三方库**（保障 ECS 离线 wheelhouse 构建不受影响）；前端新增测试开发依赖必须经 `docs/02-architecture.md` 明确列明并审批。
4. **NFR-4 安全不变式**：测试必须持续验证未登录拒绝、普通成员越权访问管理员接口返回 403、跨用户会话/图片访问隔离、云端密钥更换端点不泄漏及 Markdown XSS 拦截。
5. **NFR-5 可复现验证**：后端测试统一在 WSL venv（`$HOME/.venvs/personal-qwen/bin/python`）执行；前端测试与构建在 `frontend/` 下通过 `npm test` 与 `npm run build` 执行；CUDA 代码改动在具备 `nvcc` 的 WSL 环境下执行编译校验（如无 GPU/受限时显式汇报验证边界）。

---

## 6. 输入输出契约概览

| 模块 | 输入 | 输出 | 不变约束 |
| --- | --- | --- | --- |
| 后端 HTTP API | 现有 JSON 请求体、Cookie (`qwen_session`)、路径/查询参数 | 现有 JSON 响应、HTTP 状态码（200/201/204/401/403/404/409/422/429）、`text/event-stream` SSE 事件 | 路由表、错误 `detail` 语义、状态码与事件名（`meta`/`delta`/`done`/`error`）不变 |
| SQLite 持久层 | `data_dir/app.sqlite3` 与 `data_dir/auth.sqlite3` | 表结构、索引、WAL 模式与 UTC ISO-8601 时间戳 | 兼容存量本地与 ECS 数据库文件，无需手工迁移 |
| 前端 SPA | 浏览器交互、`/api/*` 响应与 SSE 流 | `frontend/dist` 静态产物 | FastAPI 静态托管入口与构建产物路径不变 |
| 运维脚本 CLI | 既有脚本路径与 CLI 参数/环境变量 | 标准输出提示、退出码、备份快照与 JSON 报告 | 不改变 `PROGRESS.md` 与 `docs/ecs-deployment.md` 中记载的命令入口 |
| CUDA 实验 | `bash scripts/run-cuda-memory.sh`（可选输出路径） | 标准输出单行 JSON（含 `device`、`elements`、`layouts`、`verified_all_elements` 等字段） | 全量校验失败必须返回非零退出码 |

---

## 7. 可量化验收标准（Acceptance Criteria）

- **AC-1（规则同步完成）**：仓库根目录存在 `GEMINI.md`，`.agents/rules/` 存在 `sdd-tdd-workflow.md` 与 `code-quality.md`，且内容与项目真实技术栈、测试命令、文档路径及工程红线一致。
- **AC-2（后端全量绿灯与新增覆盖）**：在 WSL venv 执行 `"$HOME/.venvs/personal-qwen/bin/python" -m pytest backend/tests -q`，原有 33 项测试 100% 通过，且新增后端重构与异常日志降级测试全部通过（预期新增 ≥ 8 项有效断言用例）。
- **AC-3（前端全量绿灯与生产构建通过）**：在 `frontend/` 执行 `npm test`，Vitest 全部用例通过（覆盖 `math.ts`、`markdown.ts`、`api.ts` 及拆分后的核心逻辑，总数 ≥ 20 项有效断言用例）；执行 `npm run build`（`vue-tsc --noEmit && vite build`）退出码为 0。
- **AC-4（样式表可读性达标）**：`frontend/src/style.css` 与 `frontend/src/auth.css` 均已格式化为多行标准 CSS（无超过 200 字符的单行多规则压缩行），且生产构建成功。
- **AC-5（脚本可测试与单测通过）**：`scripts/` 下所有 Python 脚本均含 `if __name__ == "__main__":` 保护，重复的进程停止逻辑已抽离共享模块，新增脚本单元测试在 WSL `pytest` 中 100% 通过；所有 `.sh` 均含 `set -euo pipefail`，所有 `.ps1` 均含 `$ErrorActionPreference = 'Stop'`。
- **AC-6（静态质量门禁 100% 达标）**：使用 AST/脚本全量扫描 `backend/`、`frontend/src/`、`scripts/*.py` 与 `labs/cuda-memory/access.cu`：
  - 函数长度 > 50 行的数量为 **0**；
  - 空 `except ...: pass` 或无日志/无处理的空 `catch` 数量为 **0**。
- **AC-7（CUDA 编译/结构校验与零文档删除）**：`labs/cuda-memory/access.cu` 通过 `nvcc` 语法/编译验证（且保持 JSON 字段一致）；`git status` 确认未删除任何既有 `docs/*.md`、`PROGRESS.md` 或 `reports/*` 历史文件。
