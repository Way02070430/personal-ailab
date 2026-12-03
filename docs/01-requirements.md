# 01 需求规格说明书（SDD + TDD 规范化与全仓代码整理）

> 状态：FR-1 ~ FR-9（含 AC-1 ~ AC-20）均已审批  
> 适用项目：`personal-qwen`  
> 参考既有专题文档（全部保留，不删除）：`README.md`、`PROGRESS.md`、`docs/platform.md`、`docs/accounts.md`、`docs/cloud-models.md`、`docs/ecs-deployment.md`、`docs/qwen3.5-9b.md`、`docs/local-runtime.md`、`docs/migration-checklist.md`、`docs/performance-learning.md`

---

## 1. 背景与目标

`personal-qwen` 已跑通本地 Qwen3.5-9B（`llama.cpp` CUDA）与云端通用 Chat Completions API 双模式聊天、账号隔离、ECS 容器化部署、在线备份与 CUDA 合并访存学习实验。但在前期快速验证阶段，部分源码积累了超长函数、职责混杂、静默吞异常、压缩样式表及前端/脚本测试覆盖不足等问题。

本次需求的目标是：
1. 建立项目级 SDD + TDD 规则体系（根目录 `GEMINI.md` + `.agents/rules/*.md`），让后续所有演进自动受规范约束。
2. 在**严格保持既有外部 API 契约、SQLite 表结构、脚本 CLI 入口及运行行为零破坏**的前提下，对全仓代码（`backend/`、`frontend/`、`scripts/`、`labs/cuda-memory/`）进行系统性结构整理与测试补强。
3. **（2026-11-30 需求变更新增）** 在前端无视觉变化的结构重构（FR-3）完成并由测试锁定之后，单独开展**前端视觉美化与体验增强**（FR-7）：品牌更名为 **AI Lab**，在保留现有浅色、青绿主色调设计方向的基础上统一打磨全部界面（聊天主界面、登录/改密、模型设置、账号管理），新增深色模式、移动端专项适配与若干纯前端交互增强。

---

## 2. 范围界定

### 2.1 纳入范围（In-Scope）
- **项目规则与规格文档**：`GEMINI.md`、`.agents/rules/sdd-tdd-workflow.md`、`.agents/rules/code-quality.md`、`docs/01-requirements.md`、`docs/02-architecture.md`、`docs/03-roadmap.md`。
- **后端代码与测试**：`backend/` 全部 Python 源码与 `backend/tests/` 测试套件。
- **前端代码、样式与测试**：`frontend/src/`、`frontend/tests/` 及前端测试框架配置（已确认允许引入 Vitest，具体依赖清单与理由将在 `docs/02-architecture.md` 提交确认）。
- **运维与验证脚本**：`scripts/` 下全部 Python、Bash（`.sh`）与 PowerShell（`.ps1`）脚本及新增脚本单测。
- **CUDA 学习实验**：`labs/cuda-memory/access.cu`（保持与 `scripts/run-cuda-memory.sh` 及既有 JSON 输出兼容）。

### 2.2 排除范围（Out-of-Scope）
- 新增未审批的业务功能（如 RAG 文档检索、多用户压测扩展、llama.cpp/GGML 内核改动）。FR-7、FR-8 与 FR-9 明确列出的范围除外。
- 任何需要新增或修改后端 API 才能实现的前端功能（如“重新生成回答”“编辑已发送消息”需删除/替换历史消息，现有 API 不支持），本轮不做，已确认列入后续迭代单独立项。
- 模型名称（如 `Qwen3.5-9B`）属于模型标识而非品牌，不随品牌更名修改。
- 修改 `third_party/llama.cpp/` 上游仓库或 `models/` 权重文件。
- 删除既有 `docs/*.md` 专题文档、`PROGRESS.md` 或 `reports/` 历史验收报告。

---

## 3. 存量系统功能基线（零回归红线）

所有代码整理完成后，以下既有能力必须保持 100% 行为兼容：

| 领域 | 必须保持的既有功能基线 |
| --- | --- |
| 账号与权限 | Cookie 鉴权（`qwen_session`）、登录限速、强制首次改密、退出登录、账号禁用、管理员邀请成员与成员列表；无公开注册 |
| 本地与云端对话 | 会话增删改查、个人会话/图片隔离、文字/单图（PNG/JPEG/WebP ≤ 6MB）提问、SSE 流式输出、中途停止、刷新历史恢复、Markdown 与 KaTeX 公式渲染、DOMPurify XSS 过滤 |
| 云端模型配置与配额 | HTTPS 校验（本机回环允许 HTTP）、独立后端密钥文件绑定 `base_url`、`/api/cloud/test` 连接测试；输出预算与成员云端每日配额策略按 FR-9 变更执行 |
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

### FR-7 前端视觉美化与体验增强（`frontend/`，2026-11-30 需求变更新增）

> 前置条件：FR-3（T07–T14）全部完成且测试全绿。FR-7 在新的原子任务中执行，与无视觉变化的结构重构分开提交，便于定位回归。

- **FR-7.1 品牌更名**：界面可见品牌由 “Qwen Lab / QwenLab” 统一更名为 **“AI Lab”**，覆盖侧边栏品牌区、欢迎页标识、登录页、`index.html` 的 `<title>` 与图标标识；聊天助手头像改为中性的 AI Lab 标识。模型名称文案（`Qwen3.5-9B`、云端 `model_id`）保持不变。
- **FR-7.2 设计令牌（Design Tokens）体系**：在 CSS 自定义属性中统一定义颜色（主色、语义色：成功/警告/危险/信息）、中性色阶、字号阶梯、间距阶梯、圆角、阴影、动效时长与缓动；全部组件样式改用令牌引用，消除散落的硬编码色值（允许 KaTeX 等第三方样式例外）。
- **FR-7.3 方向 A：保留现有风格的细节打磨**：保持浅色基调与青绿主色（`--accent` 色系），优化以下方面：
  - 侧边栏：会话列表悬停/选中态、分组标题层级、模型状态卡片、底部账号区（账号操作收纳为头像菜单）。
  - 消息区：用户气泡与助手回答的排版层级、行高与最大阅读宽度；Markdown 元素（标题、列表、引用、表格、行内代码、分割线、链接）统一样式。
  - 代码块：带语言标签的标题栏、**一键复制按钮**、语法高亮（亮/暗两套配色）、横向滚动不撑破布局。
  - 输入区：聚焦态、附件预览卡片、发送/停止按钮状态过渡。
  - 统一的按钮、输入框、下拉菜单、弹窗、Toast 组件外观与过渡动效；尊重 `prefers-reduced-motion`。
- **FR-7.4 全部界面统一**：`AuthGate.vue`（登录、强制改密、修改密码）、`ProviderSettings.vue`（模型设置）、`AccountManager.vue`（账号管理）、重命名/删除确认弹窗与聊天主界面使用同一套令牌与组件样式。
- **FR-7.5 深色模式**：提供“浅色 / 深色 / 跟随系统”三态主题，默认跟随系统（`prefers-color-scheme`）；用户选择持久化到 `localStorage` 键 `ai-lab-theme`；首屏加载前应用主题，避免亮暗闪烁；Markdown、KaTeX 公式、代码高亮、图片预览在深色下均可读。
- **FR-7.6 移动端专项适配**：
  - 断点：`≤ 760px` 为手机布局（沿用现有断点），`761–1080px` 为平板布局。
  - 侧边栏在手机端为带遮罩的抽屉，支持点击遮罩/`Escape` 关闭，打开时锁定背景滚动。
  - 使用 `100dvh` 与 `env(safe-area-inset-*)` 适配刘海屏与底部手势条；输入区贴底且不被软键盘遮挡。
  - 输入框字号 ≥ 16px（避免 iOS 聚焦自动放大），可点击区域 ≥ 40×40px。
  - 弹窗在手机端以底部面板或全宽方式展示；表格与代码块可横向滚动。
- **FR-7.7 纯前端交互增强**（均不需要新增或修改后端 API）：
  1. 代码块复制按钮（见 FR-7.3），复制成功显示“已复制”反馈。
  2. 图片附件支持**粘贴**（剪贴板图片）与**拖拽**上传，沿用既有 PNG/JPEG/WebP ≤ 6MB 校验与“模型不支持识图”提示。
  3. 键盘快捷键：`Ctrl/⌘ + K` 聚焦会话搜索，`Ctrl/⌘ + Shift + O` 新建对话，`Ctrl/⌘ + /` 打开快捷键帮助面板，`Escape` 关闭弹窗/菜单（沿用）；快捷键帮助面板列出全部快捷键。
  4. 主题切换入口（头像菜单内）。
- **FR-7.8 可访问性**：正文文字与背景对比度满足 WCAG AA（≥ 4.5:1），交互元素有可见的 `:focus-visible` 焦点环；图标按钮保留 `aria-label`；弹窗保留焦点进入与关闭后焦点归还（沿用现有行为）。
- **FR-7.9 行为与契约不变**：FR-7 只改视觉与上述增强交互，不改变 `/api/*` 调用、SSE 处理、DOMPurify 清洗配置、`AuthGate` ↔ `App` 组件接口及既有 `localStorage` 键（`qwen-provider`、`qwen-max-tokens`、`qwen-local-max-tokens`、`qwen-cloud-max-tokens`、`qwen-budget-version`、`qwen-conversation`）的含义与键名。

### FR-8 公网 HTTPS 上线与 ICP 备案合规展示（2026-12-01 需求变更新增）

> 前置条件：ICP 备案已审核通过（编号 `湘ICP备2026059213号`，主域名 `wang-ailab.cn`）；阿里云 DNS A 记录（`@`、`www`）与 ECS 安全组（TCP 80/443）在切公网流量前配置就绪。

- **FR-8.1 ICP 备案号前端合规展示**：
  - 在未登录首页（`AuthGate.vue` 登录/改密页底部）与登录后主界面（`ChatSidebar.vue` 底部）**均展示** ICP 备案号 `湘ICP备2026059213号`。
  - 备案号以可点击外链渲染，指向工信部备案管理系统 `https://beian.miit.gov.cn/`，包含 `target="_blank"` 与 `rel="noopener noreferrer"`，文字清晰、样式遵循既有设计令牌（支持浅色/深色模式、无硬编码十六进制色值，不破坏视口锁定与侧边栏布局）。
  - 备案信息集中维护于前端常量模块，便于后续追加网站序号或公安联网备案号。
- **FR-8.2 公网域名与 HTTPS 反向代理配置（`deploy/`）**：
  - 以 `wang-ailab.cn` 为主域名启用 Caddy 自动 HTTPS 证书签发与续期，HTTP（80）自动跳转 HTTPS（443）。
  - 支持 `www.wang-ailab.cn` 永久重定向至 `https://wang-ailab.cn`（保留请求路径与查询参数）。
  - 在公网模式下开启 `PERSONAL_QWEN_SECURE_COOKIES=1`，停用原 `127.0.0.1:18010` 私有查看入口；保留 `127.0.0.1:18080` 本机模型加密隧道与原有安全响应头、`10MB` 请求体上限不变。
- **FR-8.3 公网端到端验收脚本增强（`scripts/check-ecs-platform.py`）**：
  - 在保持无参默认行为向后兼容的前提下，支持通过参数指定目标地址（如 `--base-url https://wang-ailab.cn`）与报告路径，并可选校验 `www` 域名跳转与公网 HTTPS 安全 Cookie 属性（`Secure` / `HttpOnly`）及首页/静态资源中的备案号展示。
  - 完整执行公网端到端验收：未登录 401 拒绝、登录与安全 Cookie、云端模型列表只读检测（不产生付费生成）、本地 `llama.cpp` 隧道的文字生成/单图问答/图片回取/流式停止/历史持久化与测试会话清理。
- **FR-8.4 杭州 ECS 同步升级与零数据丢失上线**：
  - 升级前在 ECS 执行在线备份（`/opt/personal-qwen/setup/backup-platform.py`）并完成 `--verify` 复验。
  - 将最新后端模块化代码、AI Lab 前端改版、FR-8 备案号展示与 HTTPS 配置按白名单打包（复用既有离线 wheelhouse，不新增后端运行时依赖），上传至 ECS `/opt/personal-qwen/app` 重建镜像并以 `compose.yaml` + `compose.https.yaml` 启动，保持 `/var/lib/personal-qwen` 存量数据与权限不变。
  - 上线验收后同步更新 `docs/ecs-deployment.md`、`PROGRESS.md` 及 `reports/` 验收证据，严禁写入裸公网 IP、密码或密钥。

### FR-9 取消云端与本地模型输出上限及成员云端每日配额（2026-12-02 需求变更新增）

> 变更依据：用户已明确确认（1）云端与本地模型均默认不限输出、不向上游发送 `max_tokens`，同时保留按需手选具体上限的能力；（2）管理员与普通成员一致，取消普通成员 2,048 输出截断及每日 10 次云端请求配额；（3）代码与测试完成后先备份再离线部署至杭州 ECS 并同步更新线上 `cloud-config.json`。

- **FR-9.1 默认不传 `max_tokens` 与可选上限**：
  - 云端模型与本地模型默认 `default_output_tokens` 与 `max_output_tokens` 均为 `null`（不限）。
  - 当单次对话请求未指定 `max_tokens`（或前端选择“不限”）且模型未配置默认输出上限时，后端发往上游 `/chat/completions`（云端 API 或本地 `llama.cpp`）的 JSON 请求体**不得包含 `max_tokens` 字段**，由服务商或本地引擎默认上限决定。
  - 用户按需手选具体输出上限（如 `1024 / 4096 / 8192 / 12288 / 16384` 或更高合法正整数）时，后端仅在有效且不超过已配置 `max_output_tokens`（若已配置）的前提下，将 `"max_tokens": <int>` 透传至上游。
  - 移除 `CloudConfig` 与 `ChatInput` 中写死的 `16384` 硬上限：`max_tokens`、`default_output_tokens`、`max_output_tokens` 允许为 `null` 或 `32..2000000` 范围内的正整数；若为正整数，仍须满足 `default <= max < context_size`（仅对非空项校验）。
- **FR-9.2 取消普通成员 `2048` 截断与每日 10 次云端请求配额**：
  - `/api/status?provider=cloud`、`/api/cloud` 与 `/api/conversations/{id}/messages` 不再对非管理员（`member`）截断 `max_output_tokens` / `default_output_tokens` 至 `2048`。
  - 默认取消普通成员每日 10 次云端请求配额：`Settings.member_cloud_daily_requests` 默认为 `None`（不限），`deploy/compose.yaml` 移除/关闭 `10` 次默认限制；保留 `AuthStore.reserve_cloud` 与 `cloud_usage` 表结构向后兼容（仅当显式配置正整数环境变量 `PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS` 时启用）。
  - 既有管理员权限边界（如禁止普通成员查看/修改云端密钥命令、调用 `PUT /api/cloud`、`POST /api/cloud/test` 或管理账号）与并发防滥用控制（单用户同时 1 条、全局 `max_active_requests`）保持不变。
- **FR-9.3 本地 `Qwen3.5-9B` 启动参数放开**：
  - `configs/qwen3.5-9b.json` 的 `server.default_output_tokens` 与 `server.max_tokens` 更新为 `null`。
  - `scripts/serve-qwen.sh` 在 `max_tokens` 为 `null` 或 `<= 0` 时向 `llama-server` 传递 `--predict -1`（由模型 EOS 或 `n_ctx=32768` 自然终止，不再在 16,384 tokens 强制截断）。
- **FR-9.4 前端输出上限交互升级**：
  - `useModelStatus.ts` 将默认预算升级为 `null`（不限），升级预算版本键以清理旧版写死的 `12288` / `2048` 缓存，并按 provider（`local`/`cloud`）持久化 `'unlimited'` 或用户手选数值。
  - `ProviderSettings.vue` 中：
    - 底部“当前对话输出上限”下拉框新增并默认选中 `不限（模型默认）`，同时保留按需手选具体 token 上限；
    - 管理员云端配置表单的“最大输出 tokens”与“默认输出预算”允许留空（表示不限），移除 `max="16384"` 与 `required` 约束；
    - 普通成员云端只读视图在 `max_output_tokens` 为 `null` 时展示 `不限（服务商默认）`。
- **FR-9.5 杭州 ECS 同步备份、部署与线上配置更新**：
  - 升级前在 ECS 执行在线备份并 `--verify` 复验；按白名单重新打包（不带 `--data`，不新增后端运行时依赖）并离线重建 `platform` 容器，保留 `/var/lib/personal-qwen` 存量数据与权限不变。
  - 将 ECS `/var/lib/personal-qwen/cloud-config.json` 的 `default_output_tokens` 与 `max_output_tokens` 同步更新为 `null`（不改动密钥文件与数据库）。
  - 同步重启本机 `Qwen3.5-9B`（生效 `--predict -1`）并确认 `127.0.0.1:18080/health` 与公网 `https://wang-ailab.cn` 正常在线。

### FR-10 开放新用户自助注册与初始 10 名额管控（2026-12-04 需求变更新增）

> 变更依据：用户已明确确认用于向面试官展示项目的自助注册方案：（1）采用纯公开自助注册（选型 1A：用户名 + 密码 + 确认密码）+ 反代真实 IP 限速 + 原子名额上限；（2）仅统计自助注册账号，初始名额为 10，管理员禁用已注册账号不返还名额；（3）注册开关与名额持久化存入 `auth.sqlite3`，由管理员在“账号管理”界面实时查看与调整；（4）登录页不展示具体剩余名额，注册成功后直接签发登录 Cookie 且 `must_change_password = False`；（5）普通成员云端配额保持现状，仅在来源为回环反代时读取 `X-Forwarded-For`；（6）保持未初始化管理员前 fail-closed，同步更新既有测试契约，实现并验收完成后同步发布至杭州 ECS 线上环境。

- **FR-10.1 公开自助注册接口与原子名额控制**：
  - 新增公开注册接口 `POST /api/auth/register`（加入 `PUBLIC_API_PATHS`，继续受 CSRF `Origin`/`Sec-Fetch-Site` 校验与 `application/json` 约束）。
  - 输入字段：`username`（3～32 位 `[a-z0-9][a-z0-9_.-]{2,31}`，自动去首尾空格并转小写）与 `password`（12～128 字符，沿用独立随机盐 scrypt 存储）。
  - **Fail-Closed 安全红线**：在首个管理员尚未初始化（`first_admin() is None`）前，拒绝所有注册请求（返回 `403`，禁止任何匿名抢注管理员或提前创建普通账号）。
  - **仅计自助注册且不返还**：仅统计通过自助注册创建的账号数（管理员及管理员通过 `POST /api/admin/users` 手动创建的同学账号不计入且不受名额限制）；管理员禁用某个自助注册账号后，已消耗名额**不返还**。
  - **并发原子防超发**：在 SQLite `BEGIN IMMEDIATE` 事务内原子检查“存在管理员、注册开关开启且已用自助注册数 < 名额上限”并写入用户记录，确保多并发请求严格不超过名额上限；注册关闭或名额用尽时返回 `403`。
  - **注册即登录**：成功注册的账号固定为 `role="member"`、`disabled=False`、`must_change_password=False`；返回 `201` 及 `{"user": ...}`（响应头 `Cache-Control: no-store`），同时吊销旧会话（若有）并直接下发 7 天有效期的 `HttpOnly`、`SameSite=Strict`（按 `secure_cookies` 控制 `Secure`）会话 Cookie。
  - 用户名已存在返回 `409`，参数校验失败返回 `422`，上述失败路径均不消耗名额。
- **FR-10.2 可信回环反代真实 IP 提取与注册限速**：
  - 抽取可信客户端 IP 解析函数：仅当 TCP 对端（`request.client.host`）为本机回环地址（`127.0.0.1` 或 `::1`）且存在 `X-Forwarded-For` 请求头时，取最右侧非空地址作为客户端来源 IP（防止客户端伪造左侧 `X-Forwarded-For` 绕过限速）；非回环直连时忽略 `X-Forwarded-For`，直接使用对端 IP。
  - 新增持久化于 `auth.sqlite3` 的注册速率限制（15 分钟滑动窗口，服务重启不清空）：
    - 同一来源 IP 15 分钟内最多 **5 次注册尝试**，超限返回 `429`；
    - 同一来源 IP 15 分钟内最多 **2 次成功注册**，超限返回 `429`。
  - 既有登录接口（`POST /api/auth/login`）复用同一可信 IP 解析逻辑，避免 Caddy 反代后所有公网登录共享 `127.0.0.1` 限速桶。
- **FR-10.3 持久化注册配置与管理员后台管控接口**：
  - 在 `auth.sqlite3` 中持久化注册设置（自动初始化，默认 `enabled=True`、`quota=10`）并向后兼容存量 `users` 表（自动为旧库补齐自助注册来源标识，既有账号统一归为非自助注册，不占用 10 个新名额，无需手工迁移脚本）。
  - 扩展 `GET /api/auth/me` 响应，新增布尔字段 `registration_open`（仅当 `first_admin() is not None`、注册开关开启且 `used < quota` 时为 `true`；**不暴露**已用/剩余名额具体数字）。
  - 新增管理员接口（仅限 `role == "admin"`，普通成员及未登录访问分别返回 `403` / `401`）：
    - `GET /api/admin/registration`：返回 `{enabled, quota, used, remaining, open}`；
    - `PUT /api/admin/registration`：支持更新 `enabled`（布尔）与 `quota`（`0..10000` 整数），立即生效无需重启容器；下调 `quota <= used` 时停止新注册且不影响存量账号。
- **FR-10.4 前端登录/注册切换与管理员名额管理界面**：
  - `AuthGate.vue`：
    - 当 `setupRequired === false` 且 `registrationOpen === true` 时，登录卡片支持在“登录”与“注册新账号”视图间切换；注册表单包含用户名、密码（12～128 字符）、确认密码（前端校验两次一致），**不展示**剩余名额数字。
    - 注册成功后直接进入学习空间主界面（清理 `localStorage` 中 `qwen-conversation` 缓存），不触发首次改密页。
    - 当 `registrationOpen === false` 时，不展示注册切换入口；若页面停留期间名额被用尽或被管理员关闭，提交注册收到 `403` 后展示错误提示并同步更新界面状态。
  - `AccountManager.vue`：
    - 顶部新增“自助注册管控”面板，展示实时统计（已用 `used` / 上限 `quota`、剩余 `remaining`、当前对外状态），支持管理员切换开关与修改名额上限并即时保存。
    - 账号列表保持原有创建/禁用/启用能力，同时标注账号类型（管理员 / 自助注册 / 管理员创建）。
- **FR-10.5 安全与配额边界保持及 ECS 线上发布**：
  - 新注册成员与既有普通成员权限完全一致：会话与图片严格本人隔离、禁止访问 `/api/admin/*` 与修改云端配置、继续受单用户 1 并发与全局并发上限约束、云端每日配额继续保持现状（由 `PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS` 控制）。
  - 本地后端与前端全量单测、构建与质量门禁通过后，按既定 ECS 安全发布流程执行：升级前在线备份与 `--verify` 复验 → 离线打包重建 `platform` 容器（不带 `--data`、不新增后端运行时依赖）→ 线上 `https://wang-ailab.cn` 健康与注册状态实测验收，并更新相关文档与报告。

---

## 5. 非功能需求（NFR）

1. **NFR-1 向后兼容性**：对外 REST API 路径/方法/字段、SSE 事件格式、`app.sqlite3` / `auth.sqlite3` 表结构、Dockerfile 与 `deploy/compose*.yaml` 启动命令零破坏变更。
2. **NFR-2 代码质量度量**：治理范围内的 Python、TypeScript（`.ts` 及 `.vue` `<script>`）、CUDA C++ 函数体长度全部 ≤ 50 行；零空 `except: pass` / 空 `catch {}`。
3. **NFR-3 依赖治理**：后端运行时依赖 `backend/requirements.txt` 与 `requirements-runtime.lock.txt` **不新增第三方库**（保障 ECS 离线 wheelhouse 构建不受影响）；前端新增测试开发依赖必须经 `docs/02-architecture.md` 明确列明并审批。FR-7 前端依赖原则（用户已授权由实现方评估）：样式采用手写 CSS 自定义属性，**不引入** Tailwind 或 UI 组件库；仅在收益明确时引入单一轻量运行时依赖（拟引入 `highlight.js` 核心 + 按需注册常用语言用于代码高亮），版本与体积预算在 `docs/02-architecture.md` 锁定。
6. **NFR-6 前端性能预算**：FR-7 完成后生产构建 JS 总产物（gzip）相较 FR-3 完成时的基线增长 ≤ 60 KB；流式输出继续保持 ≥ 120ms 分帧刷新，不因代码高亮导致明显卡顿（高亮仅对已闭合代码块执行，或在流式结束后执行）。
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

FR-7 验收标准（统一以 `frontend/` 下 `npm test` 与 `npm run build` 退出码为 0 作为门禁，不做浏览器截图对比）：

- **AC-8（品牌更名完成）**：`frontend/src/` 与 `frontend/index.html` 中不再出现 `QwenLab`、`Qwen Lab`、`Qwen<span class="brand-light">Lab` 等旧品牌文案（由测试扫描源码断言）；模型名 `Qwen3.5-9B` 仍保留。
- **AC-9（设计令牌与主题）**：Vitest 覆盖主题模块：三态切换、`ai-lab-theme` 持久化读写、非法存储值回退为“跟随系统”、跟随系统时响应 `prefers-color-scheme` 变化并更新 `<html data-theme>`；静态扫描断言组件样式文件中硬编码十六进制色值仅出现在令牌定义块内（第三方样式除外）。
- **AC-10（交互增强有测试）**：Vitest 覆盖：代码块渲染含语言标签与复制按钮且经 DOMPurify 清洗后仍不允许 `<script>`/事件属性；粘贴与拖拽图片复用同一校验函数（类型不符、超过 6MB 被拒并提示）；快捷键处理函数对 `Ctrl/⌘ + K`、`Ctrl/⌘ + Shift + O`、`Ctrl/⌘ + /`、`Escape` 分发正确且输入法组合输入中不误触发。
- **AC-11（零回归）**：FR-3 阶段建立的全部前端测试在 FR-7 完成后不修改断言、100% 通过；`AuthGate` ↔ `App` 接口、既有 `localStorage` 键与 API 调用路径保持不变；FR-7 新增前端测试 ≥ 15 项有效断言用例。
- **AC-12（质量与体积）**：FR-7 新增/修改代码满足 AC-6（函数 ≤ 50 行、零空 `catch`）与 AC-4（CSS 多行可读）；`npm run build` 输出的 JS gzip 总量满足 NFR-6。

FR-8 验收标准：

- **AC-13（备案号展示与前端门禁）**：Vitest 覆盖备案号展示组件/区域，断言未登录页（`AuthGate.vue`）与登录后侧边栏（`ChatSidebar.vue`）均渲染 `湘ICP备2026059213号`，链接为 `https://beian.miit.gov.cn/` 且具备 `target="_blank"` 与 `rel="noopener noreferrer"`；`frontend/` 执行 `npm test` 与 `npm run build` 全绿，满足 `styleTokens.test.ts` 与 NFR-6 体积预算。
- **AC-14（HTTPS 配置与验收脚本单测门禁）**：`deploy/Caddyfile.https` 与 `deploy/compose.https.yaml` 支持 `wang-ailab.cn` 主站与 `www.wang-ailab.cn` 重定向，缺少 `SITE_DOMAIN` 时拒绝加载；`scripts/check-ecs-platform.py` 新增的参数解析、安全 Cookie 校验与重定向校验逻辑由 `backend/tests/` 单测覆盖，WSL `pytest backend/tests -q` 全量通过且满足 AC-6（函数 ≤ 50 行、无空 `except: pass`）。
- **AC-15（ECS 数据安全升级）**：切流升级前完成 ECS 在线快照与 `--verify` 复验；重建容器并切 HTTPS 后，`/var/lib/personal-qwen` 存量账号、会话与图片完好保留，权限维持 `0700/0600`（UID 10001），`platform` 容器状态为 `healthy`。
- **AC-16（公网 HTTPS 完整实测验收）**：实测 `https://wang-ailab.cn` 证书有效且正常加载含备案号的新版 AI Lab 界面；`http://wang-ailab.cn` 与 `https://www.wang-ailab.cn` 正确重定向至 `https://wang-ailab.cn`；登录 Cookie 携带 `Secure` 与 `HttpOnly`；公网 `scripts/check-ecs-platform.py` 端到端通过（云端只读探测 `paid_cloud_generations: 0` + 本机模型隧道文字/单图/停止/持久化及清理），验收报告落盘至 `reports/`。

FR-9 验收标准：

- **AC-17（后端无输出上限与成员配额取消门禁）**：WSL `pytest backend/tests -q` 全量通过，并覆盖：云端与本地默认不传 `max_tokens` 时上游请求体不含 `max_tokens` 键；显式传 `max_tokens`（含 `> 16384`）时正确透传；配置 `max_output_tokens` 时超出仍返回 422；普通成员不再受 2,048 截断且默认不触发每日 10 次 429 配额限制；显式配置正整数 `member_cloud_daily_requests` 时配额机制仍可用；后端满足 AC-6（函数 ≤ 50 行、零空 `except: pass`）。
- **AC-18（本地启动脚本放开 `--predict`）**：`configs/qwen3.5-9b.json` 的 `max_tokens`/`default_output_tokens` 为 `null`；`scripts/serve-qwen.sh` 解析为 `--predict -1`（由脚本单测覆盖），同时不破坏 `check-qwen.py` 与 `benchmark-inference.py`。
- **AC-19（前端不限输出交互与门禁）**：Vitest 覆盖 `useModelStatus`（默认 `null`、升级版本清理旧缓存、`'unlimited'` 与手选数字双向持久化、有服务端上限时裁剪）及 `ProviderSettings.vue`（默认“不限”、手选具体上限、留空保存 `null`、非管理员展示“不限”）；`frontend/` 执行 `npm test` 与 `npm run build` 全绿且满足 AC-6 与 NFR-6。
- **AC-20（ECS 备份升级、线上配置更新与实测在线）**：完成 ECS 在线备份 + `--verify`、离线镜像重建与 `/var/lib/personal-qwen/cloud-config.json` 更新为 `null`；实测 `platform` 容器 `healthy`、`https://wang-ailab.cn/api/health` 正常、本机 `Qwen3.5-9B` 以 `--predict -1` 重启并通过 ECS `127.0.0.1:18080/health` 验证，且不新增后端运行时依赖、不丢失存量数据。

FR-10 验收标准：

- **AC-21（后端自助注册、原子名额与安全门禁）**：WSL `pytest backend/tests -q` 全量通过，并覆盖：
  - 未初始化管理员时 `POST /api/auth/register` 拒绝注册（返回 `403`）且 `GET /api/auth/me` 返回 `registration_open: false`；
  - 正常注册返回 `201`、直接签发登录 Cookie、`role == "member"`、`must_change_password is False`，且新账号可正常访问个人会话并仍受隔离与非管理员 403 边界约束；
  - 仅统计自助注册名额（管理员与管理员手动建号不占名额）、禁用已注册账号不返还名额；
  - 并发提交超过剩余名额的注册请求时，成功数量严格等于剩余名额（零超发），其余返回 `403`；
  - 重复用户名返回 `409`、非法用户名/短密码返回 `422` 且不扣减名额；
  - 跨站请求与非 JSON 注册请求仍被 CSRF 中间件拦截（`403`/`415`）；
  - 仅在回环对端时从 `X-Forwarded-For` 最右侧提取客户端 IP，非回环直连忽略该头；单 IP 15 分钟内超 5 次注册尝试或超 2 次成功注册均返回 `429`；
  - 管理员 `GET/PUT /api/admin/registration` 可实时查看用量、开关及调额，普通成员访问返回 `403`；
  - 存量旧版 `auth.sqlite3` 自动无损迁移，且满足 AC-6（`backend/*.py` 单函数 ≤ 50 行、零空 `except: pass`、扁平模块布局）。
- **AC-22（前端注册与后台管控交互门禁）**：Vitest 覆盖 `AuthGate.vue`（`registration_open: true` 时可切换注册、密码不一致前端拦截、注册成功直接进入主界面、界面不展示剩余名额数字；`registration_open: false` 时隐藏注册入口）及 `AccountManager.vue`（展示已用/上限/剩余名额、切换开关与更新名额上限调用 `PUT /api/admin/registration`）；`frontend/` 执行 `npm test` 与 `npm run build` 退出码为 0，且满足 AC-4、AC-6 与 NFR-6。
- **AC-23（零新增第三方依赖与全仓回归通过）**：`backend/requirements*.txt` 与 `frontend/package.json` 不新增任何第三方依赖；后端全量 `pytest`、前端全量 `npm test` 与 `npm run build` 均 100% 通过。
- **AC-24（ECS 线上安全升级与实测验收）**：升级前完成 ECS 在线备份与 `--verify` 复验；离线打包并重建 `platform` 容器后，存量 `/var/lib/personal-qwen` 账号、会话、图片与云端配置零丢失，`platform` 容器状态为 `healthy`；实测公网 `https://wang-ailab.cn/api/health` 返回 `200`，`GET /api/auth/me` 返回 `registration_open: true`（且不含剩余名额字段），线上新版前端正确加载；同步更新 `docs/accounts.md`、`PROGRESS.md` 并留存本次验收证据。
