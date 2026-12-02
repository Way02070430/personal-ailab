# Personal Qwen 项目规则与上下文

本文件为 `personal-qwen` 项目的根目录全局规则（始终生效），配套专项规范位于 `.agents/rules/`：
- SDD + TDD 工作流与防作弊纪律：`.agents/rules/sdd-tdd-workflow.md`
- 全仓代码质量与模块边界规范：`.agents/rules/code-quality.md`

---

## 1. 项目基础上下文

- **项目定位**：面向个人及少量同学的技术学习聊天平台，支持本地 Qwen3.5-9B（`llama.cpp` CUDA）与云端通用 Chat Completions API（已验证 DeepSeek Flash）双模式切换；按“先跑通功能，再测瓶颈，最后优化”推进。
- **核心技术栈**：
  - **后端**：Python 3.12、FastAPI、Uvicorn、httpx、Pillow、SQLite（`app.sqlite3` 会话库 + `auth.sqlite3` 账号库）
  - **前端**：Vue 3、TypeScript、Vite、Marked、DOMPurify、KaTeX
  - **运维与实验**：Python / Bash / PowerShell 脚本（`scripts/`）、Docker Compose + Caddy（`deploy/`）、独立 CUDA C++ 实验（`labs/cuda-memory/`）
- **包管理与测试环境**：
  - **后端测试（统一在 WSL venv 执行）**：`"$HOME/.venvs/personal-qwen/bin/python" -m pytest backend/tests -q`
  - **后端依赖锁定**：`backend/requirements.txt`、`backend/requirements-dev.txt`、`backend/requirements.lock.txt`、`backend/requirements-runtime.lock.txt`（注意 ECS 为离线 wheelhouse 构建）
  - **前端包管理与校验**：`npm`（`frontend/` 目录下执行 `npm test` 与 `npm run build`）
- **核心文档路径**：
  - **SDD 规格文档**：
    - 需求规格：`docs/01-requirements.md`
    - 架构设计：`docs/02-architecture.md`
    - 交付路线：`docs/03-roadmap.md`
  - **既有专题参考文档（保留为参考，不得随意删除）**：
    - `README.md`、`PROGRESS.md`
    - `docs/platform.md`、`docs/accounts.md`、`docs/cloud-models.md`、`docs/ecs-deployment.md`、`docs/qwen3.5-9b.md`、`docs/local-runtime.md`、`docs/migration-checklist.md`、`docs/performance-learning.md`

---

## 2. 目录结构与边界

| 路径 | 职责与修改边界 |
| --- | --- |
| `backend/` | FastAPI 应用、账号权限、SQLite 存储、云端连接配置及后端单元测试 |
| `frontend/` | Vue 3 + TypeScript 前端应用、样式与前端单元测试 |
| `scripts/` | 模型下载/启停、平台启停、账号与密钥维护、在线备份、验收与性能基准脚本 |
| `labs/cuda-memory/` | 独立 CUDA 合并访存学习实验（未接入推理引擎） |
| `configs/` | 模型锁定参数（`qwen3.5-9b.json`）与 `llama.cpp` 版本锁定（`llama-cpp.lock.json`） |
| `deploy/`、`Dockerfile` | ECS 容器镜像、Compose 与 Caddy 配置 |
| `third_party/llama.cpp/` | 独立上游 Git 仓库（被 `.gitignore` 排除），非专门内核优化任务禁止改动 |
| `models/`、`reports/`、`logs/` | 权重文件、历史带日期验收证据、运行日志；不要删除历史 `reports/` 证据 |

---

## 3. 核心工程红线与契约不变式

1. **安全与隐私红线**：
   - 严禁将密码、API Key、SSH 私钥、公网裸 IP、SQLite 数据库或私有数据目录内容写入代码、文档或提交到 Git。
   - 云端密钥必须仅保存在后端独立的 `cloud-credential.json`（`0600` 权限）并与 `base_url` 绑定，更换端点时绝不透传旧密钥。
   - 严禁放宽图片归属校验、账号 Cookie 隔离、管理员权限校验或 Markdown DOMPurify XSS 清洗。
2. **数据与环境边界**：
   - 本地实例（`:8010`）与 ECS 云端实例（`:8012` 私有隧道）的账号、会话、图片与配置各自独立，绝不自动同步。
   - 严禁把“历史测试通过”或“配置文件存在”表述为“服务当前在线 / 公网 HTTPS 已验收 / 模型已加速”。所有运行态结论必须有当次实测证据。
3. **兼容性与零破坏**：
   - 代码重构必须保持既有 HTTP API 路径、状态码、SSE 事件协议（`event:` / `data:`）、`backend.app:app` 启动入口、SQLite 表结构及脚本 CLI 调用方式向后兼容，除非在已审批的 SDD 规格中明确变更。

---

## 4. 经验沉淀（动态更新区）

> 开发过程中若遇到反复踩坑的 API 用法、环境约束或项目专属约定，经用户确认后补充于此：

- 所有持久化时间字段统一使用 UTC ISO-8601 字符串（`datetime.now(timezone.utc).isoformat()`），禁止使用本地时区时间戳；普通成员云端每日 10 次配额按 UTC 日期统计。
- 后端运行时依赖受 ECS 离线 wheelhouse（`.cache/ecs-transfer/wheelhouse/`）约束，新增任何后端运行时依赖前必须评估离线构建影响并经用户同意。
- `backend/tests` 存在 Starlette 对 httpx `TestClient` 的历史弃用告警，处理依赖升级前勿随意篡改现有测试断言。
- 本地引擎运行能力（如视觉支持与上下文窗口）必须以运行时 `/props` 为准，而非仅依赖模型自述。
- `Dockerfile` 使用 `COPY backend/*.py /app/backend/`（仅扁平拷贝，不递归子目录），且仅拷贝 `scripts/manage-accounts.py` 与 `scripts/configure-cloud-key.py` 至容器 `/app/scripts/`；新增后端模块必须保持在 `backend/*.py` 扁平层级，且上述两个脚本不得依赖 `scripts/` 内其他自定义模块。
- 前端测试环境锁定 `jsdom`（禁止切换回 `happy-dom`）：`happy-dom` 的 `NodeIterator` 未在遍历 `removeChild` 时按标准调整游标，会导致 `DOMPurify.sanitize()` 提前中止并漏检 XSS。
- 视口锁定型 CSS Grid 布局（`.workspace` `height: 100dvh; overflow: hidden`）必须声明 `grid-template-rows: minmax(0, 1fr)`，且网格子项 `.main-panel` / `.sidebar` 必须声明 `min-height: 0; overflow: hidden`，否则长输出会撑高网格行并裁切底部输入框、阻塞滚动。
- Windows 开启 Clash TUN 虚拟网卡时，WSL2 会镜像出 `mtu 9000` 的 `eth1` 并接管默认路由，导致对外 SSH（含 OpenSSH 9.6 默认 `sntrup761` 密钥交换）与 TLS/大包触发 PMTU 黑洞；必须在 `socket.connect()` **之前**设置 `TCP_MAXSEG=1360`（见 `scripts/ssh_tcp_clamp.py` 与 `scripts/check-ecs-platform.py` 的 `_ClampedBackend`；`httpcore` 内置 `socket_options` 在 `connect()` 之后才执行，对 Linux SYN MSS 协商无效）。
- Windows NVIDIA 驱动 `621.01`（暴露 CUDA 13.5）与 WSL2 CUDA 12.8 附带的旧版 `nsys 2024.6.2`/`ncu 2025.1.1` 不兼容（分别报 `CUPTI_ERROR_INVALID_DEVICE` 与 `LibraryNotLoaded`）；在不改动 CUDA 12.8 与驱动的前提下，应使用并存安装的 `/opt/nvidia/nsight-systems/2026.1.3/bin/nsys` 与 `/opt/nvidia/nsight-compute/2026.2.1/ncu`（硬件计数器需在 Windows NVIDIA 控制面板开启「允许所有用户访问 GPU 性能计数器」）。
