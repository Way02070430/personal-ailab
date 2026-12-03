# 02 技术与架构设计说明书

> 状态：已审批（§4.5 及 §4.1 版本锁定为 2026-11-30 新增，已于同日审批）  
> 依据需求文档：[01-requirements.md](01-requirements.md)  
> 适用范围：`backend/`、`frontend/`、`scripts/`、`labs/cuda-memory/`

---

## 1. 总体架构与关键约束

本次架构重构遵循“**对外零破坏、对内高内聚、每函数 ≤ 50 行、全链路可测试**”原则，并显式遵守以下从现有部署配置中识别出的硬性约束：

1. **ECS Docker 构建约束（`Dockerfile`）**：
   - `Dockerfile` L8 使用 `COPY backend/*.py /app/backend/`（仅拷贝扁平模块，不递归子包），因此后端拆分后的新模块统一保持在 `backend/*.py` 扁平层级，确保零改动兼容 ECS 镜像构建。
   - `Dockerfile` L11 仅拷贝 `scripts/manage-accounts.py` 与 `scripts/configure-cloud-key.py` 至容器 `/app/scripts/`，因此这两个脚本不得依赖 `scripts/` 内其他自定义模块（仅可依赖标准库与 `backend.*`）。
   - `Dockerfile` L6-7 使用离线 wheelhouse 构建，因此后端**不新增任何运行时第三方依赖**。
2. **向后兼容导出约束**：
   - `backend.app:app`、`backend.app.create_app(...)`、`backend.auth.AuthStore`、`backend.auth.COOKIE`、`backend.providers`、`backend.settings`、`backend.store` 均保持既有导入路径与签名不变。
   - SQLite 数据库文件（`app.sqlite3`、`auth.sqlite3`）表结构、索引、HTTP 路由、状态码、SSE 事件名（`meta`、`token`、`done`、`error`）与 CUDA JSON 输出字段全部保持兼容。

---

## 2. 目标目录结构

```text
personal-qwen/
├── GEMINI.md                           # 项目级全局规则
├── .agents/rules/
│   ├── sdd-tdd-workflow.md             # SDD + TDD 工作流规则
│   └── code-quality.md                 # 代码质量与分层约定
├── docs/
│   ├── 01-requirements.md              # SDD 需求规格（已审批）
│   ├── 02-architecture.md              # SDD 技术与架构设计（本文）
│   ├── 03-roadmap.md                   # SDD 原子任务路线图（待生成）
│   └── *.md                            # 既有 8 篇专题参考文档（完整保留）
├── backend/                            # 扁平模块布局（兼容 Dockerfile）
│   ├── __init__.py
│   ├── settings.py                     # 环境变量与模型默认配置加载（既有）
│   ├── store.py                        # 会话与消息 SQLite 持久层（既有）
│   ├── providers.py                    # 云端配置校验与密钥隔离存储（既有）
│   ├── auth_store.py                   # [新增] scrypt 密码哈希、登录限速、会话/配额 SQLite 存储
│   ├── auth_middleware.py              # [新增] 纯 ASGI 鉴权、CSRF/Origin、权限与资源归属中间件
│   ├── auth.py                         # [重构] Pydantic 模型、auth_router 及向后兼容导出
│   ├── media.py                        # [新增] 图片 Base64 校验/缩放落盘、提示词与视觉能力问答构建
│   ├── runtime.py                      # [新增] 本地 /props 与健康探测（含显式日志）、云端连接探测
│   ├── generation.py                   # [新增] GenerationManager：并发校验、上游 SSE 消费与取消回收
│   ├── routes.py                       # [新增] FastAPI 业务路由注册（健康/状态/云端/会话/图片/停止/生成）
│   ├── app.py                          # [重构] 精简应用工厂 create_app、lifespan、异常处理与静态挂载
│   └── tests/
│       ├── helpers.py                  # 既有测试辅助
│       ├── test_auth.py                # 既有认证与隔离测试
│       ├── test_backup.py              # 既有备份校验测试
│       ├── test_chat.py                # 既有聊天与流式停止测试
│       ├── test_cloud.py               # 既有云端接入测试
│       ├── test_refactor_units.py      # [新增] 拆分模块单测（异常日志降级、media/runtime/generation/middleware）
│       └── test_scripts.py             # [新增] scripts 共享停止模块、备份辅助与无副作用导入测试
├── frontend/
│   ├── package.json                    # 更新 test 脚本为 Vitest 并新增审批后的 devDependencies
│   ├── vitest.config.ts                # [新增] Vitest 配置（happy-dom 环境）
│   ├── src/
│   │   ├── main.ts                     # 入口（既有）
│   │   ├── api.ts                      # [重构] HTTP/SSE 封装、强类型 SseEvent 与显式错误读取
│   │   ├── math.ts                     # KaTeX 扩展（既有）
│   │   ├── markdown.ts                 # Marked + DOMPurify + 缓存（既有）
│   │   ├── composables/
│   │   │   ├── useModelStatus.ts       # [新增] 本地/云端状态轮询、输出预算持久化与状态文案
│   │   │   └── useChatSession.ts       # [新增] 会话列表、切换、流式分帧刷新、停止、导出与重命名/删除
│   │   ├── components/
│   │   │   ├── ChatSidebar.vue         # [新增] 侧边栏（新建、搜索、分组列表、模型状态、账号操作）
│   │   │   ├── ChatMessageList.vue     # [新增] 欢迎页快捷卡片与消息列表渲染
│   │   │   └── ChatComposer.vue        # [新增] 输入区、图片预览、模型切换芯片与发送/停止按钮
│   │   ├── App.vue                     # [重构] 顶层编排器（顶栏 + 子组件 + 弹窗与快捷键）
│   │   ├── AuthGate.vue                # 既有鉴权壳组件（复核函数长度与错误处理）
│   │   ├── AccountManager.vue          # 既有账号管理弹窗（复核函数长度与错误处理）
│   │   ├── ProviderSettings.vue        # 既有模型配置弹窗（复核函数长度与错误处理）
│   │   ├── style.css                   # [格式化] 还原为标准多行可读 CSS
│   │   └── auth.css                    # [格式化] 还原为标准多行可读 CSS
│   └── tests/
│       ├── math.test.ts                # [迁移] Vitest 数学公式测试
│       ├── markdown.test.ts            # [新增] Markdown/KaTeX/DOMPurify XSS 与缓存淘汰测试
│       ├── api.test.ts                 # [新增] api() 错误解析、401 事件、SSE 分片与断连测试
│       ├── useModelStatus.test.ts      # [新增] 模型状态刷新、预算裁剪与降级日志测试
│       └── useChatSession.test.ts      # [新增] 流式刷新、停止、重命名/删除与导出测试
├── scripts/
│   ├── process_control.py              # [新增] 共享 PID 读取、/proc 身份校验与 SIGTERM 等待逻辑
│   ├── stop-platform.py                # [重构] 复用 process_control + main() 入口
│   ├── stop-qwen.py                    # [重构] 复用 process_control + main() 入口
│   ├── stop-ecs-links.py               # [重构] 复用 process_control + main() 入口
│   ├── backup-platform.py              # [重构] 拆分 51 行 main() 为单一职责子函数
│   ├── benchmark-inference.py          # [重构] 拆分 118 行 main() 为单一职责子函数
│   ├── check-*.py / package-ecs.py /   # [重构] 补充 main() + if __name__ == "__main__": 保护
│   │   preview-accounts.py /
│   │   manage-accounts.py /
│   │   configure-cloud-key.py
│   └── *.sh / *.ps1                    # [核查] 已确认含 set -euo pipefail / $ErrorActionPreference='Stop'
└── labs/cuda-memory/
    └── access.cu                       # [重构] 拆分 68 行 main() 为 5 个单一职责函数
```

---

## 3. 后端模块划分与接口契约（`backend/`）

### 3.1 模块职责与关键签名

| 模块 | 职责边界 | 核心导出 / 接口契约 |
| --- | --- | --- |
| `backend/auth_store.py` | 密码 scrypt 哈希与校验、SQLite 账号/会话/限速/云端配额存储 | `COOKIE`, `SESSION_SECONDS`, `password_hash()`, `verify_password()`, `valid_password()`, `AuthStore`（内部拆出 `_init_schema`, `_enforce_rate_limits`, `_record_attempts`） |
| `backend/auth_middleware.py` | 纯 ASGI 中间件（保障 SSE 断连取消传播）、Origin/CSRF 检查、权限与会话/图片归属校验、响应安全头 | `AuthMiddleware`（内部拆出 `_deny`, `_check_csrf_and_content_type`, `_authorize`, `_check_resource_access`, `_wrap_send`） |
| `backend/auth.py` | 认证/管理员路由与 Pydantic 请求体；统一 re-export `AuthStore`、`AuthMiddleware`、`COOKIE`、`password_hash` 等 | `LoginInput`, `AccountInput`, `PasswordInput`, `DisabledInput`, `auth_router(settings)`（路由处理函数拆为独立辅助函数，确保 `auth_router` ≤ 50 行） |
| `backend/media.py` | Data URI 图片校验/缩放落盘、系统提示词组装、视觉能力直答判定 | `save_image(data_uri: str, directory: Path) -> str`<br>`build_system_prompt(settings: Settings, runtime: dict) -> str`<br>`model_messages(conversation: dict, user_id: str, image_dir: Path, settings: Settings, runtime: dict) -> list[dict]`<br>`match_vision_capability_reply(content: str, has_image: bool, runtime: dict, config: CloudConfig \| None) -> str \| None` |
| `backend/runtime.py` | 本地引擎 `/props`、`/health`、`/v1/models` 探测；云端公共配置裁剪与 `/models` 连通测试 | `fetch_local_runtime(client: httpx.AsyncClient, settings: Settings) -> dict`<br>`probe_local_status(client: httpx.AsyncClient, settings: Settings, active_count: int) -> dict`<br>`build_cloud_public(cloud: CloudRegistry, settings: Settings, user: dict) -> dict`<br>`probe_cloud_connection(cloud: CloudRegistry, cloud_client: httpx.AsyncClient) -> dict` |
| `backend/generation.py` | 并发槽位与配额前置校验、上游流式请求消费、checkpoint/finish 指标汇总、取消与断连回收、SSE 编码 | `sse_event(name: str, value: dict) -> str`<br>`class GenerationManager`: `active_count`, `cancel_all()`, `cancel(conversation_id)`, `start_stream(app, conversation_id, body, user) -> StreamingResponse`（内部拆分 `_validate_request`, `_resolve_limits`, `_build_upstream_request`, `_consume_upstream_stream`, `_build_metrics`, `_run_generation`） |
| `backend/routes.py` | 业务 REST 路由注册（薄控制层，委托 `runtime`、`store`、`generation`） | `ChatInput`, `RenameInput`, `CreateInput`, `create_api_router(settings: Settings, cloud: CloudRegistry, manager: GenerationManager, image_dir: Path) -> APIRouter` |
| `backend/app.py` | FastAPI 应用工厂、lifespan 管理、全局异常处理器、静态资源挂载与兼容导出 | `create_app(settings: Settings \| None = None, transport=None, cloud_transport=None) -> FastAPI`<br>`app = create_app()`<br>兼容 re-export：`save_image`, `model_messages`, `sse_event as event` |

### 3.2 显式错误处理与日志契约
- `backend/runtime.py` 使用 `logger = logging.getLogger("personal_qwen.runtime")`：
  - 当本地 `/health`、`/v1/models` 或 `/props` 探测触发 `(httpx.HTTPError, KeyError, ValueError)` 时，调用 `logger.warning("Local model status probe failed: %s", error)`，再返回 `online=False, ready=False` 的降级状态，彻底消除 `except ...: pass`。
- `backend/generation.py` 使用 `logger = logging.getLogger("personal_qwen.generation")`：
  - 上游连接错误或未预期异常在向前端返回受控错误提示前，以 `logger.warning` / `logger.exception` 记录不含密钥与用户敏感内容的上下文日志（`conversation_id`、`provider`、异常类型）。

---

## 4. 前端架构与测试依赖方案（`frontend/`）

### 4.1 拟引入的测试开发依赖（需审批确认）

依据 `code-quality.md`“严禁幻觉依赖”纪律，以下**仅作为 `frontend/package.json` 的 `devDependencies`** 引入（不进入生产包 `frontend/dist`，也不影响后端离线 wheelhouse）：

| 包名 | 用途 | 选择理由 |
| --- | --- | --- |
| `vitest@5.1.2` | 前端单元测试运行器 | 与当前项目 `vite`（8.4.0）和 TypeScript 配置原生复用，支持 ESM、模块 Mock、定时器控制与快照/断言 |
| `happy-dom@21.0.4` | 轻量 DOM 测试环境 | 为 `DOMPurify`、`localStorage`、`window.dispatchEvent`（401 会话过期事件）及 Vue 组件挂载提供浏览器 API，启动速度显著快于 `jsdom` |
| `@vue/test-utils@2.6.0` | Vue 3 官方组件测试库 | 支持挂载与测试拆分后的组件及依赖生命周期钩子的 composables |

> 兼容性说明（2026-11-30 实测 `npm view`）：`vitest@5.1.2` 的 peerDependency 为 `vite: ^6.4.0 || ^7.0.0 || ^8.0.0`，与 `vite@8.4.0` 兼容；版本按项目惯例精确锁定（不带 `^`）。如安装时仍出现 peerDependency 冲突将暂停汇报，不盲目 `--force`。
>
> 环境说明：Node.js（v22.23.4）仅安装在 Windows 侧（`C:\Users\PC\AppData\Local\pi-node\current`），WSL 内无 `node`；前端 `npm test` / `npm run build` 在 Windows PowerShell 的 `frontend/` 目录下执行。

### 4.2 强类型 SSE 与 API 契约（`frontend/src/api.ts`）

消除 `streamMessage` 回调中的 `data: any`，明确事件联合类型：

```ts
export type SseEvent =
  | { name: 'meta'; data: { conversation: Conversation; user_id: string; assistant_id: string } }
  | { name: 'token'; data: { delta: string } }
  | { name: 'done'; data: { message: Message; detail: string | null } }
  | { name: 'error'; data: { message: Message; detail: string | null } }
```

- 抽取辅助函数：`readErrorDetail(response: Response): Promise<string>`（显式检查 `content-type` 并安全处理非 JSON 错误页，记录解析告警而不静默吞错）、`consumeSseBuffer(buffer: string, onEvent: (event: SseEvent) => void): { rest: string; finished: boolean }`。
- 保持 `api<T>(path, options)` 与 `streamMessage(id, payload, signal, onEvent)` 函数长度均 ≤ 50 行，对外调用语义清晰。

### 4.3 Composables 与组件拆分契约

| 模块 | 职责 | 关键导出 / Props & Emits |
| --- | --- | --- |
| `composables/useModelStatus.ts` | 管理 `provider`、`model`、`maxTokens`、`modelName`、`statusText`；持久化本地/云端预算；状态轮询失败时通过 `console.warn` 记录并置离线 | `useModelStatus()` 返回 `{ provider, model, maxTokens, modelName, statusText, refreshStatus, setLimit, switchProviderState }` |
| `composables/useChatSession.ts` | 管理会话列表、当前会话、消息流节流缓冲（120ms）、停止生成、图片选择校验、Markdown 导出、重命名/删除与 Toast 通知；消除 `App.vue` L233 等静默 `catch`，改为 `console.warn` 显式记录 | `useChatSession(deps)` 返回状态与操作集合（每个动作函数 ≤ 50 行） |
| `components/ChatSidebar.vue` | 侧边栏品牌、新建按钮、搜索框、今日/更早分组会话、模型状态入口、账号按钮与用户信息 | Props: `open`, `user`, `conversations`, `groups`, `selected`, `search`, `provider`, `model`, `modelName`, `statusText`<br>Emits: `close`, `new-chat`, `select`, `update:search`, `open-model`, `open-accounts`, `password`, `logout` |
| `components/ChatMessageList.vue` | 加载态、欢迎页与 4 张快捷提问卡、对话消息列表、Markdown 渲染、复制按钮与指标底栏 | Props: `loading`, `messages`, `provider`, `model`, `modelName`, `copied`<br>Emits: `fill-prompt`, `copy` |
| `components/ChatComposer.vue` | 回到底部按钮、离线/云端/识图提示条、附件预览、自适应文本框、工具栏与发送/停止按钮 | Props: `draft`, `attachment`, `generating`, `canSend`, `nearBottom`, `hasMessages`, `provider`, `model`, `modelName`<br>Emits: `update:draft`, `send`, `stop`, `scroll-bottom`, `open-model`, `refresh-status`, `pick-image`, `remove-attachment` |
| `App.vue` | 顶层编排器：组合 `useModelStatus` + `useChatSession`，渲染顶栏、三个子组件、弹窗（`ProviderSettings`、`AccountManager`、重命名/删除确认）与键盘 `Escape` 监听 | Props: `{ user: User }`, Emits: `{ logout: []; password: [] }`（与 `AuthGate.vue` 接口 100% 不变） |

### 4.4 样式表格式化规范
- 对 `frontend/src/style.css`（28.8 KB / 20 行）和 `frontend/src/auth.css`（2.1 KB / 1 行）进行无损 AST/词法级多行格式化，保留全部 CSS 变量、选择器、媒体查询与声明顺序，零视觉回归。

### 4.5 FR-7 前端视觉美化与体验增强架构

> 前置：§4.1–§4.4（T07–T14）全部完成。本节新增内容在 FR-7 原子任务中实现。

#### 4.5.1 新增运行时依赖（实现方评估，用户已授权）

| 包名 | 用途 | 引入方式与体积控制 | 不选替代方案的理由 |
| --- | --- | --- | --- |
| `highlight.js@11.12.0`（`dependencies`） | Markdown 代码块语法高亮 | 只导入 `highlight.js/lib/core`，按需注册约 16 种语言：`python`、`javascript`、`typescript`、`bash`、`shell`、`json`、`c`、`cpp`、`java`、`go`、`rust`、`sql`、`yaml`、`xml`（含 HTML）、`css`、`markdown`；**不启用自动语言检测**（省体积、省 CPU）；未知语言按纯文本转义。预计 gzip 增量 ≈ 30–40 KB，满足 NFR-6 的 ≤ 60 KB | `shiki` 体积大且需异步加载 WASM/主题；`prismjs` 维护停滞、需全局挂载；手写高亮正确性无法保证 |

- **不引入** `marked-highlight`：直接通过 `Marked.use({ renderer: { code } })` 接入，减少一个依赖。
- **不导入** highlight.js 自带主题 CSS：token 配色在 `styles/code.css` 中引用设计令牌实现，亮暗两套自动切换。
- 不引入 Tailwind 或 UI 组件库；图标继续使用既有 `@lucide/vue`。

#### 4.5.2 目录结构增量

```text
frontend/
├── index.html                      # [修改] <title> 改为 “AI Lab · 个人 AI 空间”；meta theme-color 双值（亮/暗 media）
├── src/
│   ├── main.ts                     # [修改] 挂载前调用 initTheme()；样式入口不变（style.css + auth.css）
│   ├── brand.ts                    # [新增] BRAND_NAME = 'AI Lab'、BRAND_TAGLINE 等品牌常量（单一来源）
│   ├── theme.ts                    # [新增] 主题纯函数：读写偏好、解析、应用到 <html>
│   ├── attachments.ts              # [新增] 图片校验与读取（文件选择/粘贴/拖拽共用）
│   ├── shortcuts.ts                # [新增] 快捷键解析纯函数与快捷键清单（帮助面板数据源）
│   ├── markdown.ts                 # [修改] 新增代码块渲染器（语言标签 + 复制按钮 + 高亮），DOMPurify 配置不放宽
│   ├── highlight.ts                # [新增] highlight.js core 注册与 highlightCode(code, lang) 封装
│   ├── composables/
│   │   ├── useTheme.ts             # [新增] 主题响应式状态 + matchMedia 监听与清理
│   │   └── useShortcuts.ts         # [新增] 全局 keydown 绑定，按 shortcuts.ts 解析结果分发
│   ├── components/
│   │   ├── BrandMark.vue           # [新增] AI Lab 标识（内联 SVG + 文字），用于侧边栏/欢迎页/登录页/助手头像
│   │   ├── ModalShell.vue          # [新增] 统一弹窗外壳：遮罩、标题栏、关闭按钮、焦点进入/归还、手机端底部面板
│   │   ├── UserMenu.vue            # [新增] 头像菜单：账号管理（管理员）、修改密码、主题切换、快捷键、退出登录
│   │   ├── ThemeSwitch.vue         # [新增] 浅色/深色/跟随系统三段切换
│   │   ├── ShortcutHelp.vue        # [新增] 快捷键帮助面板（基于 ModalShell）
│   │   ├── ChatSidebar.vue         # [修改] 品牌区改用 BrandMark，账号按钮收纳进 UserMenu
│   │   ├── ChatMessageList.vue     # [修改] 代码块复制事件委托、助手头像改用 BrandMark
│   │   └── ChatComposer.vue        # [修改] 粘贴/拖拽图片、拖拽悬停态
│   ├── App.vue                     # [修改] 接入 useTheme、useShortcuts、ShortcutHelp、ModalShell；手机端抽屉滚动锁定
│   ├── AuthGate.vue                # [修改] 套用令牌与 BrandMark（鉴权逻辑与对外接口不变）
│   ├── ProviderSettings.vue        # [修改] 内容放进 ModalShell，套用统一表单样式（逻辑不变）
│   ├── AccountManager.vue          # [修改] 内容放进 ModalShell，套用统一表单/列表样式（逻辑不变）
│   ├── style.css                   # [修改] 改为样式聚合入口，仅含按顺序排列的 @import
│   ├── auth.css                    # [修改] 登录/改密样式改用令牌（路径不变，满足 AC-4）
│   └── styles/
│       ├── tokens.css              # [新增] 设计令牌：浅色默认、深色覆盖、跟随系统兜底
│       ├── base.css                # [新增] reset、排版、:focus-visible、滚动条、reduced-motion、通用按钮/输入
│       ├── layout.css              # [新增] workspace、sidebar、topbar、抽屉与断点
│       ├── chat.css                # [新增] 欢迎页、消息、指标底栏
│       ├── markdown.css            # [新增] Markdown 元素、表格、KaTeX 深色适配
│       ├── code.css                # [新增] 代码块标题栏、复制按钮、hljs token 配色
│       ├── composer.css            # [新增] 输入区、附件预览、提示条、拖拽悬停态
│       └── overlays.css            # [新增] 弹窗/底部面板、下拉菜单、Toast、头像菜单
└── tests/
    ├── theme.test.ts               # [新增] AC-9 主题三态、持久化、非法值回退、系统变化响应
    ├── styleTokens.test.ts         # [新增] AC-9 静态扫描：styles/*.css（除 tokens.css）与 auth.css 无硬编码十六进制色值
    ├── brand.test.ts               # [新增] AC-8 源码扫描：无旧品牌文案、保留 Qwen3.5-9B
    ├── attachments.test.ts         # [新增] AC-10 类型/大小校验、读取失败提示
    ├── shortcuts.test.ts           # [新增] AC-10 快捷键解析、IME 组合输入不触发、Mac ⌘ / Win Ctrl
    ├── markdownCode.test.ts        # [新增] AC-10 代码块结构、语言标签、高亮开关、XSS 不放宽（不修改 markdown.test.ts 既有断言）
    └── ChatMessageList.test.ts     # [新增] AC-10 代码块复制按钮事件委托与“已复制”反馈
```

#### 4.5.3 设计令牌规范（`styles/tokens.css`）

主题切换规则：

```css
:root { color-scheme: light; /* 浅色令牌 */ }
:root[data-theme='dark'] { color-scheme: dark; /* 深色令牌 */ }
@media (prefers-color-scheme: dark) {
  :root:not([data-theme]) { color-scheme: dark; /* 深色令牌：JS 执行前的跟随系统兜底，减少首屏闪烁 */ }
}
```

> 不在 `index.html` 写内联脚本：为将来启用 CSP（`script-src 'self'`）留余地。JS 执行前由上面的 `@media` 兜底完成跟随系统；只有在“手动选择与系统相反”时，首屏可能有一瞬间的颜色切换，属于已知且可接受的取舍。

| 类别 | 令牌（示例命名） | 说明 |
| --- | --- | --- |
| 表面 | `--color-bg`、`--color-surface`、`--color-surface-raised`、`--color-surface-sunken`、`--color-overlay` | 页面背景、卡片、浮层、凹陷区、遮罩 |
| 边框 | `--color-border`、`--color-border-strong` | 分割线、输入框边框 |
| 文本 | `--color-text`、`--color-text-muted`、`--color-text-subtle`、`--color-text-inverse` | 正文 ≥ 4.5:1 对比度（AA），muted 用于次要信息 |
| 主色 | `--color-accent`、`--color-accent-hover`、`--color-accent-soft`、`--color-accent-contrast` | 沿用现有青绿 `#177563` 色系（方向 A），深色下提亮 |
| 语义色 | `--color-success`/`-soft`、`--color-warning`/`-soft`、`--color-danger`/`-soft`、`--color-info`/`-soft` | 状态点、提示条、危险按钮 |
| 代码 | `--code-bg`、`--code-header-bg`、`--code-text`、`--hl-keyword`、`--hl-string`、`--hl-number`、`--hl-comment`、`--hl-function`、`--hl-title`、`--hl-attr`、`--hl-meta` | 代码块与高亮配色 |
| 字体 | `--font-sans`、`--font-mono`、`--text-xs` ~ `--text-2xl`、`--leading-tight`/`-normal`/`-relaxed` | 字号阶梯 12/13/14/16/18/22/28px |
| 间距 | `--space-1` ~ `--space-10` | 4px 基准：4/8/12/16/20/24/32/40/48/64 |
| 圆角 | `--radius-sm`/`-md`/`-lg`/`-xl`/`-full` | 6/10/14/20/9999px |
| 阴影 | `--shadow-sm`/`-md`/`-lg` | 深色下降低不透明度并辅以边框 |
| 动效 | `--duration-fast`/`-base`/`-slow`、`--ease-standard`、`--ease-emphasized` | 120/200/320ms；`prefers-reduced-motion: reduce` 时全部置为 `0.01ms` |
| 布局 | `--sidebar-width`、`--content-max`、`--topbar-height`、`--safe-top`/`--safe-bottom` | `--safe-*` 映射 `env(safe-area-inset-*)` |

- 迁移期在 `tokens.css` 保留旧变量别名（`--accent`、`--text`、`--muted`、`--line` 指向新令牌），全部样式迁移完成的任务中删除别名。
- 硬编码十六进制色值只允许出现在 `tokens.css`；KaTeX 自带 CSS 属于第三方，不在扫描范围内。

#### 4.5.4 模块接口契约

```ts
// theme.ts
export type ThemePreference = 'light' | 'dark' | 'system'
export type ResolvedTheme = 'light' | 'dark'
export const THEME_STORAGE_KEY = 'ai-lab-theme'
export function readThemePreference(storage: Storage): ThemePreference      // 非法值/缺失 → 'system'
export function writeThemePreference(storage: Storage, value: ThemePreference): void
export function resolveTheme(preference: ThemePreference, systemDark: boolean): ResolvedTheme
export function applyTheme(root: HTMLElement, resolved: ResolvedTheme): void // 设置 data-theme 与 color-scheme
export function initTheme(win: Window): ResolvedTheme                       // main.ts 挂载前调用

// composables/useTheme.ts
export function useTheme(): {
  preference: Ref<ThemePreference>
  resolved: ComputedRef<ResolvedTheme>
  setPreference(value: ThemePreference): void
} // 内部监听 matchMedia('(prefers-color-scheme: dark)') 的 change，在 onScopeDispose 中移除

// attachments.ts
export const IMAGE_TYPES = ['image/png', 'image/jpeg', 'image/webp'] as const
export const MAX_IMAGE_BYTES = 6 * 1024 * 1024
export interface Attachment { name: string; data: string }
export function validateImageFile(file: File): string | null  // 返回错误文案或 null（文案沿用现有）
export function readImageFile(file: File): Promise<Attachment> // FileReader 失败 → reject Error('图片读取失败，请重新选择。')
export function firstImageFromTransfer(data: DataTransfer | null): File | null // 粘贴/拖拽取第一张图片

// shortcuts.ts
export type ShortcutAction = 'focus-search' | 'new-chat' | 'toggle-help' | 'escape'
export interface ShortcutInfo { action: ShortcutAction; keys: string[]; label: string }
export function resolveShortcut(event: KeyboardEvent, isMac: boolean): ShortcutAction | null
//   event.isComposing === true 时一律返回 null；Mac 用 metaKey，其余用 ctrlKey
export function shortcutList(isMac: boolean): ShortcutInfo[]

// composables/useShortcuts.ts
export function useShortcuts(handlers: Partial<Record<ShortcutAction, () => void>>): void

// highlight.ts
export function highlightCode(code: string, lang: string | undefined): { html: string; language: string }
//   已注册语言 → hljs 高亮；未注册/缺省 → 转义后的纯文本，language 为 'text'

// markdown.ts（对外签名向后兼容：第二个参数可选）
export function renderMarkdown(content: string, options?: { highlight?: boolean }): string
//   缓存键包含 highlight 标志；流式消息传 { highlight: false }，完成后传 true（满足 NFR-6）
```

代码块渲染输出（经 DOMPurify 清洗后保留的结构）：

```html
<div class="code-block">
  <div class="code-header">
    <span class="code-lang">python</span>
    <button type="button" class="code-copy" data-code-copy aria-label="复制代码">复制</button>
  </div>
  <pre><code class="hljs language-python">…</code></pre>
</div>
```

- 复制按钮**不使用内联事件**：`ChatMessageList.vue` 在消息容器上监听 `click`，命中 `[data-code-copy]` 时读取同一 `.code-block` 内 `code` 的 `textContent` 写入剪贴板，按钮文案临时变为“已复制” 1.8s。
- DOMPurify 配置保持现有 `FORBID_TAGS` 不变；`button`、`class`、`data-*` 属于 DOMPurify 默认允许项，事件属性（`on*`）仍会被剥离——由 `markdownCode.test.ts` 断言。

#### 4.5.5 组件接口变更（仅内部组件，`AuthGate` ↔ `App` 接口不变）

| 组件 | 接口 |
| --- | --- |
| `BrandMark.vue` | Props: `size?: 'sm' \| 'md' \| 'lg'`、`withText?: boolean` |
| `ModalShell.vue` | Props: `title: string`、`labelledby?: string`、`size?: 'sm' \| 'md' \| 'lg'`；Emits: `close`；Slots: `default`、`footer`。负责遮罩点击关闭、焦点进入第一个可交互元素、关闭后焦点归还；手机端（≤ 760px）以底部面板展示 |
| `UserMenu.vue` | Props: `user: User`、`theme: ThemePreference`；Emits: `open-accounts`、`password`、`logout`、`update:theme`、`open-shortcuts` |
| `ThemeSwitch.vue` | Props: `modelValue: ThemePreference`；Emits: `update:modelValue`；使用 `role="radiogroup"` |
| `ShortcutHelp.vue` | Props: `items: ShortcutInfo[]`；Emits: `close` |
| `ChatSidebar.vue` | 在 §4.3 基础上：移除独立账号按钮区，新增 Props `theme`，新增 Emits `update:theme`、`open-shortcuts`（透传 `UserMenu`） |
| `ChatComposer.vue` | 在 §4.3 基础上：新增 Emits `attach-file(file: File)`（粘贴/拖拽/文件选择统一走该事件，由 App 调用 `validateImageFile` + `readImageFile`） |

#### 4.5.6 响应式与移动端策略

| 断点 | 布局 |
| --- | --- |
| `> 1080px` | 侧边栏常驻（`--sidebar-width: 272px`），消息区最大阅读宽度 `--content-max: 760px` |
| `761–1080px` | 侧边栏可收起（沿用 `sidebarOpen`），收起后内容区占满 |
| `≤ 760px` | 侧边栏为左侧抽屉 + 遮罩；打开时对 `body` 加 `overflow: hidden` 并在关闭/卸载时恢复；顶栏与输入区分别留出 `env(safe-area-inset-top/bottom)`；根容器高度用 `100dvh`（`100vh` 兜底）；`textarea` 字号 16px；弹窗以底部面板展示；表格与代码块容器 `overflow-x: auto` |

- 所有可点击元素最小命中区域 40×40px；悬停效果包在 `@media (hover: hover)` 中，避免触屏“粘滞悬停”。

#### 4.5.7 测试策略（对应 AC-8 ~ AC-12）

- 纯函数模块（`theme.ts`、`attachments.ts`、`shortcuts.ts`、`highlight.ts`）优先单测，`matchMedia`、`FileReader`、`navigator.clipboard` 用 happy-dom 或最小桩替身，只隔离浏览器 I/O。
- 静态扫描类测试（`brand.test.ts`、`styleTokens.test.ts`）用 `node:fs` 读取源码文件做断言，不依赖浏览器。
- FR-3 阶段既有测试文件不改断言；FR-7 新增测试 ≥ 15 项有效断言用例。
- 体积门禁：记录 T14 完成时 `npm run build` 的 JS gzip 总量作为基线，FR-7 最后一个任务复核增量 ≤ 60 KB。

---

## 5. 运维与验证脚本架构（`scripts/`）

### 5.1 共享进程停止模块（`scripts/process_control.py`）
将 `stop-platform.py`、`stop-qwen.py`、`stop-ecs-links.py` 重复的 PID 文件检查、`/proc/<pid>` 进程身份校验与 `SIGTERM` 等待循环抽取为可单测纯函数模块：

```python
@dataclass(frozen=True)
class ProcessTarget:
    label: str
    pid_file: Path
    verify: Callable[[Path, list[bytes]], bool]
    missing_message: str
    exited_message: str
    mismatch_message: str
    stopped_message: str
    timeout_message: str

def stop_verified_process(
    target: ProcessTarget,
    *,
    proc_root: Path = Path("/proc"),
    killer: Callable[[int, int], None] = os.kill,
    sleeper: Callable[[float], None] = time.sleep,
    wait_steps: int = 100,
    interval: float = 0.1,
) -> str: ...
```

- 依赖注入 `proc_root`、`killer`、`sleeper`，使单元测试无需真实发信号即可完整覆盖：PID 不存在、进程已退出清理陈旧 PID、进程身份不匹配拒绝误杀、正常 SIGTERM 退出、等待超时报错 5 条路径。

### 5.2 超长脚本拆分与入口保护
- **`scripts/backup-platform.py`**：拆分为 `parse_args()`、`copy_databases(data, snapshot)`、`copy_attachments(data, snapshot)`、`copy_configs(data, snapshot)`、`write_manifest(snapshot)`、`create_snapshot(data)`、`main()`，保留 `read_db`、`digest`、`inspect`、`verify` 既有函数名与签名（确保 `backend/tests/test_backup.py` 兼容）。
- **`scripts/benchmark-inference.py`**：拆分为 `parse_args()`、`build_initial_report(args)`、`probe_health_rtt(client)`、`prepare_engine_fixture(client)`、`run_completion(client, prompt, output, cache)`、`run_prefix_experiment(...)`、`run_prompt_sweep(...)`、`main()`。
- **其余顶层执行脚本**：为 `check-cloud.py`、`check-ecs-platform.py`、`check-long-output.py`、`check-platform.py`、`check-qwen.py`、`configure-cloud-key.py`、`manage-accounts.py`、`package-ecs.py`、`preview-accounts.py`、`stop-*.py` 补齐 `main()` + `if __name__ == "__main__":` 守卫（单函数 ≤ 50 行），同时保持 `manage-accounts.py` 与 `configure-cloud-key.py` 不引入其他 `scripts/` 依赖以兼容 `Dockerfile`。
- **Shell / PowerShell 脚本核查**：已确认全部 10 个 `.sh` 均已声明 `set -euo pipefail`，全部 3 个 `.ps1` 均已声明 `$ErrorActionPreference = 'Stop'`；阶段三将核查无静默错误吞咽。

---

## 6. CUDA 学习实验模块划分（`labs/cuda-memory/access.cu`）

保持 `check()`、`DeviceBuffer`、`Event`、`copy_add` kernel 与既有 stdout JSON 字段完全一致，将原 68 行 `main()` 拆分为：

1. `void ensure_vram_headroom(std::size_t array_bytes)`：校验空闲显存 ≥ `2 * array_bytes + 256 MiB`。
2. `std::vector<float> make_initial_host_data(std::size_t count)`：生成确定性输入数组。
3. `void verify_host_output(const std::vector<float>& host)`：全量元素逐项比对 `input + 1.0f`，任一偏差抛出 `std::runtime_error`。
4. `float benchmark_single_layout(const DeviceBuffer& input, DeviceBuffer& output, std::vector<float>& host, std::size_t count, unsigned blocks, unsigned threads, unsigned stride, int repeats, Event& start, Event& stop)`：执行预热、计时采样、回拷主机并调用 `verify_host_output`。
5. `void print_json_report(const cudaDeviceProp& device, std::size_t count, std::size_t bytes, unsigned threads, int repeats, const std::vector<float> (&samples)[2])`：计算中位数与有效带宽并打印单行 JSON。
6. `int main()`：组装参数、执行 7 轮交替顺序采样并捕获异常（≤ 30 行）。

---

## 7. 质量门禁与自动化校验设计

在全部原子任务完成后，执行统一校验闭环：
1. **后端与脚本全量测试（WSL venv）**：`"$HOME/.venvs/personal-qwen/bin/python" -m pytest backend/tests -q`
2. **前端全量测试与生产构建**：`cd frontend && npm test && npm run build`
3. **静态质量扫描**：校验 `backend/*.py`、`scripts/*.py`、`frontend/src/**/*.{ts,vue}`、`labs/cuda-memory/access.cu` 满足：
   - 函数长度 > 50 行数量 = `0`；
   - 空 `except ...: pass` / 静默吞异常 `catch {}` 数量 = `0`；
   - `frontend/src/style.css` 与 `frontend/src/auth.css` 无压缩单行多规则；
   - 所有 `scripts/*.py` 无副作用可导入且含 `if __name__ == "__main__":`（共享库模块 `platform_session.py` / `process_control.py` 除外）。
4. **CUDA 源码校验**：在 WSL 环境调用 `nvcc` 编译校验 `labs/cuda-memory/access.cu` 语法与链接正确性。

---

## 8. 公网 HTTPS 上线与 ICP 备案展示架构（FR-8，2026-12-01 新增）

### 8.1 前端 ICP 备案号展示模块（`frontend/`）

1. **常量集中定义（`frontend/src/brand.ts`）**：
   ```ts
   export const ICP_FILING_NUMBER = '湘ICP备2026059213号'
   export const ICP_FILING_URL = 'https://beian.miit.gov.cn/'
   ```
   后续若补充网站序号或公安联网备案号，仅需扩展本模块与 `IcpFooter.vue`。
2. **共享展示组件（`frontend/src/components/IcpFooter.vue`）**：
   - Props：`variant?: 'auth' | 'sidebar'`（默认 `'auth'`）。
   - 渲染 `<footer class="icp-footer" :class="\`icp-footer--\${variant}\`">`，内含 `<a :href="ICP_FILING_URL" target="_blank" rel="noopener noreferrer">{{ ICP_FILING_NUMBER }}</a>`。
3. **接入位置与样式约束**：
   - 未登录首页（`frontend/src/AuthGate.vue`）：在 `.auth-page` 容器内、`.auth-card` 下方挂载 `<IcpFooter variant="auth" />`；`.auth-page` 改为纵向居中 flex 布局，确保卡片居中、页脚自然置于下方且在手机端不裁切。
   - 登录后主界面（`frontend/src/components/ChatSidebar.vue`）：在 `<UserMenu />` 下方挂载 `<IcpFooter variant="sidebar" />`，保持 `.sidebar` `min-height: 0; overflow: hidden` 与 `.history-scroll` 独立滚动不变。
   - 样式全部引用既有令牌（`--color-text-subtle`、`--color-text-muted`、`--text-xs`、`--space-*`），分别写入 `frontend/src/auth.css` 与 `frontend/src/styles/layout.css`，零硬编码十六进制色值。
4. **测试覆盖**：新增 `frontend/tests/IcpFooter.test.ts`，覆盖 `IcpFooter` 外链安全属性、`AuthGate` 未登录页展示及 `ChatSidebar` 侧边栏展示，并确保 `styleTokens.test.ts` 与既有测试零回归。

### 8.2 公网反向代理与安全边界（`deploy/`）

- **`deploy/Caddyfile.https`**：新增 `www.{$SITE_DOMAIN}` 永久重定向块（`redir https://{$SITE_DOMAIN}{uri} 308`），保留 `{$SITE_DOMAIN}` 的 `10MB` 请求体限制、安全响应头（`X-Content-Type-Options`、`Referrer-Policy`、`X-Frame-Options`）与 `reverse_proxy 127.0.0.1:18011`。
- **`deploy/compose.https.yaml`**：维持 `PERSONAL_QWEN_SECURE_COOKIES: "1"` 与 `SITE_DOMAIN` 必填保护不变；启用后停用原 `127.0.0.1:18010` 私有查看入口，保留 `127.0.0.1:18080` 本机模型加密隧道。
- **后端代理头兼容确认**：`Dockerfile` 已配置 `uvicorn ... --proxy-headers --forwarded-allow-ips 127.0.0.1`，Caddy 同机回环反代自动传递 `X-Forwarded-Proto: https` 与 `Host: wang-ailab.cn`，满足 `backend/auth_middleware.py` 的同源 CSRF 校验，**无需修改后端业务代码**。

### 8.3 公网端到端验收脚本设计（`scripts/check-ecs-platform.py`）

- 在保持无参默认运行（`http://127.0.0.1:8012` → `reports/ecs-platform-smoke.json`）向后兼容的基础上，新增命令行参数：
  - `--base-url`（默认 `http://127.0.0.1:8012`）
  - `--www-host`（可选，校验 `http://` 与 `https://` 均返回 301/308 且 `Location` 指向主域名 HTTPS）
  - `--expect-icp`（可选，校验首页 HTML 或入口 JS 产物包含目标备案号与 `beian.miit.gov.cn`）
  - `--output`（默认 `reports/ecs-platform-smoke.json`，公网验收写入独立文件 `reports/ecs-public-https-smoke.json` 以保留历史证据）
- 拆分为 ≤ 50 行函数：`parse_args`、`check_www_redirect`、`check_icp_notice`、`check_session_cookie`、`run_smoke_cases`、`main`。
- 当目标为 `https://` 时，强制断言登录响应 `Set-Cookie` 包含 `qwen_ecs_session` 且具备 `Secure` 与 `HttpOnly` 属性。
- 在 `backend/tests/test_scripts.py` 追加离线单测（基于 `httpx.MockTransport`）覆盖上述校验逻辑。

### 8.4 ECS 零数据丢失发布与验收链路

```text
1. ECS 在线备份 & --verify 复验 (/var/lib/personal-qwen -> /var/lib/personal-qwen/backups/...)
2. 本机前端构建 + 复用离线 wheelhouse -> scripts/package-ecs.py（白名单源码包，不带 --data）
3. 上传源码包至 ECS /opt/personal-qwen/app -> 校验 compose.yaml + compose.https.yaml 配置
4. 离线构建新镜像并启动：SITE_DOMAIN=wang-ailab.cn docker compose -f deploy/compose.yaml -f deploy/compose.https.yaml up -d --build
5. 本机启动 llama.cpp 与 model 隧道 -> 执行公网 scripts/check-ecs-platform.py 完整验收 -> 更新文档与 reports/
```

---

## 9. 取消云端与本地输出上限及成员云端每日配额架构（FR-9，2026-12-02 新增）

### 9.1 后端配置、校验与上游请求契约

1. **`backend/settings.py`**：
   - `default_output_tokens: int | None = None`、`max_output_tokens: int | None = None`、`member_cloud_daily_requests: int | None = None`。
   - `Settings.load()` 读取 `configs/qwen3.5-9b.json` 的 `default_output_tokens` / `max_tokens`（可为 `None`）；解析环境变量 `PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS`：未设置、空字符串或 `<= 0` 映射为 `None`（不限），正整数映射为对应每日次数上限。
2. **`backend/providers.py`（`CloudConfig`）**：
   - `default_output_tokens: int | None = Field(default=None, ge=32, le=2000000)`
   - `max_output_tokens: int | None = Field(default=None, ge=32, le=2000000)`
   - `validate_budgets`：仅对非空项校验 `default_output_tokens <= max_output_tokens`、`max_output_tokens < context_size`、`default_output_tokens < context_size`。兼容存量整数配置及新增 `null` 配置。
3. **`backend/routes.py`（`ChatInput`）**：
   - `max_tokens: int | None = Field(default=None, ge=32, le=2000000)`，移除 `16384` 硬上限。
4. **`backend/runtime.py`（`build_cloud_public`）**：
   - 移除对非管理员将 `max_output_tokens` / `default_output_tokens` 截断为 `2048` 的逻辑；继续仅向管理员返回 `credential_command` 与 `credential_location`。
5. **`backend/generation.py`（`GenerationManager`）**：
   - `_PreparedTurn.output_limit: int | None`。
   - `_resolve_provider_and_limits`：优先采用 `body.max_tokens`，否则回退到 `config.default_output_tokens`（云端）或 `self.settings.default_output_tokens`（本地）；不再对非管理员截断 `2048`；仅当 `output_limit is not None and maximum is not None and output_limit > maximum` 时返回 422。
   - `_prepare_turn`：仅当 `config and user["role"] != "admin" and self.settings.member_cloud_daily_requests is not None` 时调用 `app.state.auth.reserve_cloud(...)`；`AuthStore.reserve_cloud` 与 `cloud_usage` 表结构零改动。
   - `_build_upstream_request`：仅当 `turn.output_limit is not None` 时在 `payload` 中写入 `"max_tokens": turn.output_limit`；为 `None` 时**省略 `max_tokens` 键**。
6. **`deploy/compose.yaml`**：
   - 将 `PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS` 设为 `"0"`（解析为 `None` 不限）。

### 9.2 本地推理引擎配置（`configs/` & `scripts/`）

- `configs/qwen3.5-9b.json`：`server.max_tokens` 与 `server.default_output_tokens` 设为 `null`。
- `scripts/serve-qwen.sh`：`--predict` 参数改为 `settings["max_tokens"] if settings.get("max_tokens") and settings["max_tokens"] > 0 else -1`，使 `llama-server` 不再在 16,384 tokens 强制截断。

### 9.3 前端状态与界面契约（`frontend/`）

- **`frontend/src/api.ts`**：`ModelStatus`、`CloudConfig` 的 `default_output_tokens` / `max_output_tokens` 类型更新为 `number | null`；`streamMessage` 请求体的 `max_tokens` 更新为 `number | null`（为 `null` 时传 `null` 或省略，后端统一按 `None` 处理）。
- **`frontend/src/composables/useModelStatus.ts`**：
  - `maxTokens: Ref<number | null>`，升级 `BUDGET_VERSION = '3'`，初始化时将旧版写死的数字预算重置为 `null`（不限）。
  - 持久化格式：`'unlimited'` 表示 `null`，正整数字符串表示手选上限；`refreshStatus()` 按当前 `provider` 读取存储值，若模型设置了 `max_output_tokens` 且已选值超出（或为 `null` 但服务端指定了非空 `max_output_tokens` 且要求上限），按服务端上限回退，否则保持 `'unlimited'`（`null`）或合法手选值。
- **`frontend/src/ProviderSettings.vue`**：
  - Props：`outputLimit: number | null`；Emits：`limit: [limit: number | null]`。
  - 底部“当前对话输出上限”下拉框新增首项 `<option value="">不限（模型默认）</option>`，其余档位取预设 `[1024, 4096, 8192, 12288, 16384, 32768, 65536]`（叠加当前 `outputLimit` 与服务端 `max_output_tokens`）中小于上限与上下文窗口的值。
  - 管理员云端表单的“最大输出 tokens”与“默认输出预算”支持留空（提交前空值/NaN 规范化为 `null`），移除 `max="16384"` 与 `required`。
  - 非管理员云端只读信息：`max_output_tokens === null` 时显示 `不限（服务商默认）`。

---

## 10. 开放新用户自助注册与初始 10 名额管控架构（FR-10，2026-12-04 新增）

### 10.1 数据库模型与向后兼容迁移（`backend/auth_store.py`）

保持 `auth.sqlite3` 独立存储、WAL 模式与 `PRAGMA foreign_keys=ON`，不引入任何新依赖，兼容存量本地与 ECS 数据库文件（启动时幂等迁移，零数据丢失）：

1. **`users` 表增量列**：
   - 新增列 `source TEXT NOT NULL DEFAULT 'admin'`（取值 `'admin'` 表示管理员及管理员手动创建的同学账号；`'self'` 表示通过公开自助注册创建的账号）。
   - 在 `AuthStore._init_schema()` 中通过 `PRAGMA table_info(users)` 检测，若缺少 `source` 列则执行 `ALTER TABLE users ADD COLUMN source TEXT NOT NULL DEFAULT 'admin'`，确保既有存量账号全部归为 `'admin'`，不挤占 10 个新名额。
   - `AuthStore.public(row)` 增量返回 `"source": row["source"]`（保留原有 `id`、`username`、`role`、`disabled`、`must_change_password` 字段与语义）。
2. **`registration_settings` 单行配置表**：
   ```sql
   CREATE TABLE IF NOT EXISTS registration_settings (
       id INTEGER PRIMARY KEY CHECK (id = 1),
       enabled INTEGER NOT NULL DEFAULT 1,
       quota INTEGER NOT NULL DEFAULT 10,
       updated_at REAL NOT NULL
   );
   ```
   - 初始化时执行 `INSERT OR IGNORE INTO registration_settings(id, enabled, quota, updated_at) VALUES(1, 1, 10, ?)`，保证首次启动或旧库升级后默认开放且名额上限为 `10`。
3. **持久化注册限速桶（复用 `login_attempts` 表）**：
   - 沿用现有 `login_attempts(bucket TEXT PRIMARY KEY, started_at REAL NOT NULL, attempts INTEGER NOT NULL)` 表，采用独立前缀的 SHA-256 哈希桶（900 秒窗口，重启不清空）：
     - `reg_try:<ip>`：同一来源 IP 15 分钟内最多 **5 次**注册尝试；
     - `reg_ok:<ip>`：同一来源 IP 15 分钟内最多 **2 次**成功注册。

### 10.2 后端并发防超发与认证接口契约（`backend/auth_store.py`、`backend/auth.py`、`backend/auth_middleware.py`）

保持 `backend/*.py` 扁平模块布局（兼容 `Dockerfile` 的 `COPY backend/*.py /app/backend/`）与单函数 ≤ 50 行约束：

1. **`AuthStore` 新增与复用方法（`backend/auth_store.py`）**：
   - `_validate_username(username: str) -> str`：抽取公共用户名规范化（`strip().lower()`）与正则校验（`[a-z0-9][a-z0-9_.-]{2,31}`），供 `create_user` 与 `register_user` 共用。
   - `registration_status() -> dict`：统计 `used = COUNT(*) FROM users WHERE source='self'`（忽略 `disabled`，禁用不返还名额），返回：
     ```python
     {
         "enabled": bool,
         "quota": int,
         "used": int,
         "remaining": int,   # max(0, quota - used)
         "open": bool,       # has_admin and enabled and used < quota
     }
     ```
   - `update_registration(enabled: bool, quota: int) -> dict`：校验 `0 <= quota <= 10000`（越界返回 `422`），更新 `registration_settings` 并返回最新 `registration_status()`。
   - `register_user(username: str, password: str, address: str) -> dict`（两阶段无锁哈希 + 事务原子落库）：
     1. **前置快速检查事务（`BEGIN IMMEDIATE`）**：
        - 若无管理员（`first_admin` 不存在），直接抛出 `403`（fail-closed，禁止初始化前抢注）；
        - 清理过期限速记录，校验并递增 `reg_try:<address>`（≥ 5 抛 `429`），同时校验 `reg_ok:<address>`（≥ 2 抛 `429`，暂不递增）；
        - 快速检查 `enabled == 1` 与 `used < quota`（否则抛 `403`，避免名额已满/关闭时触发昂贵 scrypt 计算）。
     2. **格式校验与锁外哈希**：调用 `_validate_username`、`valid_password`（失败抛 `422`，不占名额）并在事务外执行 `password_hash(password)`（防止持有 SQLite 写锁期间阻塞其他请求）。
     3. **原子落库事务（`BEGIN IMMEDIATE`）**：
        - 再次原子校验存在管理员、`enabled == 1`、`COUNT(*) WHERE source='self' < quota`（不满足抛 `403`）与 `reg_ok:<address> < 2`（超限抛 `429`）；
        - 插入 `users(..., role='member', disabled=0, must_change_password=0, source='self')`（用户名冲突捕获 `sqlite3.IntegrityError` 抛 `409`，不递增 `reg_ok`）；
        - 递增 `reg_ok:<address>` 计数并返回 `self.public(row)`。
2. **可信回环反代真实 IP 解析与路由契约（`backend/auth.py`）**：
   - 新增 `_client_ip(request: Request) -> str`：仅当 `request.client.host in {"127.0.0.1", "::1"}` 且 `X-Forwarded-For` 非空时，取逗号分隔列表中**最右侧**非空条目（即本机 Caddy 写入的真实对端 IP，免疫客户端伪造左侧头）；非回环直连时忽略 `X-Forwarded-For` 并直接返回 `request.client.host`。`_handle_login` 与 `_handle_register` 均复用该函数。
   - 抽取 `_issue_session_response(user: dict, request: Request, settings, status_code: int = 200) -> JSONResponse` 供登录（`200`）与注册（`201`）共用：吊销旧 Cookie、签发新 7 天会话、返回 `{"user": user}` + `Cache-Control: no-store` + `HttpOnly / SameSite=Strict / Secure` Cookie。
   - 路由变更：
     - `GET /api/auth/me`：返回 `{"user": user, "setup_required": bool, "registration_open": bool}`（**绝不**返回 `used` / `remaining` / `quota`）。
     - `POST /api/auth/register`（`status_code=201`，请求体 `AccountInput`）：执行 `register_user` 并直接返回 `_issue_session_response(..., status_code=201)`。
     - `GET /api/admin/registration`：仅管理员可访问，返回 `RegistrationStatus`。
     - `PUT /api/admin/registration`（请求体 `RegistrationConfigInput(enabled: bool, quota: int = Field(ge=0, le=10000))`）：仅管理员可访问，返回更新后的 `RegistrationStatus`。
3. **认证与 CSRF 中间件（`backend/auth_middleware.py`）**：
   - `PUBLIC_API_PATHS` 扩展为 `{"/api/health", "/api/auth/login", "/api/auth/register", "/api/auth/me"}`。
   - `POST /api/auth/register` 继续执行 `_check_csrf_and_content_type`（拒绝跨站 `Origin` / `Sec-Fetch-Site: cross-site` 与非 JSON 请求）；`/api/admin/registration` 自动命中 `path.startswith("/api/admin/")` 管理员鉴权边界。

### 10.3 前端类型、交互与样式契约（`frontend/`）

不新增第三方 npm 依赖，所有新增样式严格复用 `tokens.css` 设计令牌（无硬编码十六进制色值）：

1. **`frontend/src/api.ts`**：
   - `User` 新增可选字段 `source?: 'admin' | 'self'`。
   - 新增类型导出：
     ```ts
     export interface AuthMeResponse {
       user: User | null
       setup_required: boolean
       registration_open: boolean
     }

     export interface RegistrationStatus {
       enabled: boolean
       quota: number
       used: number
       remaining: number
       open: boolean
     }
     ```
2. **`frontend/src/AuthGate.vue` 与 `frontend/src/auth.css`**：
   - 新增状态 `registrationOpen = ref(false)`、`mode = ref<'login' | 'register'>('login')`、`confirmPassword = ref('')`。
   - `onMounted` 调用 `api<AuthMeResponse>('/auth/me')`，写入 `registrationOpen`；仅当 `!setupRequired && registrationOpen` 时展示“登录 / 注册”切换分段控件（`.auth-tabs`）。
   - 注册表单字段：用户名（3～32 字符）、密码（12～128 字符）、确认密码；前端校验两次密码一致后调用 `POST /api/auth/register`，**不展示**剩余名额数字。
   - 注册成功直接将返回 `user` 写入状态、清空密码字段与 `localStorage` 中 `qwen-conversation`，立刻进入 `<App />`；若提交时后端返回关闭/名额已满错误，提示错误并调用 `/api/auth/me` 同步关闭注册入口。
3. **`frontend/src/AccountManager.vue` 与 `frontend/src/styles/overlays.css`**：
   - 打开弹窗时并行请求 `GET /api/admin/users` 与 `GET /api/admin/registration`。
   - 新增“自助注册管控”区块（`.registration-panel`）：展示状态标签（`开放中` / `已关闭` / `名额已满`）与名额统计（`已用 used / 上限 quota，剩余 remaining`），提供复选开关与名额上限输入框，点击保存调用 `PUT /api/admin/registration` 并回显最新状态。
   - 账号列表保持禁用/启用操作，状态文案补充区分 `自助注册` 与 `管理员创建` 来源标签。

### 10.4 杭州 ECS 零数据丢失发布链路

沿用 FR-8 / FR-9 验证通过的离线发布流水线（无新增运行时依赖、无需重建 wheelhouse）：
1. 在 ECS 执行 `python3 /opt/personal-qwen/setup/backup-platform.py` 完成在线快照与 `--verify` 复验；
2. 本机完成 `frontend/` 生产构建与 `scripts/package-ecs.py` 白名单打包（不带 `--data`），上传至 ECS `/opt/personal-qwen/app`；
3. 在 ECS 执行 `docker compose -f deploy/compose.yaml -f deploy/compose.https.yaml up -d --build platform`（保留 `/var/lib/personal-qwen` 存量数据库、图片与云端配置，`auth.sqlite3` 启动时自动幂等迁移为 `enabled=1, quota=10`，存量账号 `source='admin'`）；
4. 实测验证容器 `healthy`、`https://wang-ailab.cn/api/health` 返回 `200`、`https://wang-ailab.cn/api/auth/me` 返回 `registration_open: true` 且不泄露剩余名额，落盘 `reports/ecs-registration-launch.json` 并更新 `docs/accounts.md` 与 `PROGRESS.md`。
