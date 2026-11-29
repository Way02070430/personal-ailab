# 02 技术与架构设计说明书

> 状态：待用户 Review 确认  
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
| `vitest` | 前端单元测试运行器 | 与当前项目 `vite`（8.4.0）和 TypeScript 配置原生复用，支持 ESM、模块 Mock、定时器控制与快照/断言 |
| `happy-dom` | 轻量 DOM 测试环境 | 为 `DOMPurify`、`localStorage`、`window.dispatchEvent`（401 会话过期事件）及 Vue 组件挂载提供浏览器 API，启动速度显著快于 `jsdom` |
| `@vue/test-utils` | Vue 3 官方组件测试库 | 支持挂载与测试拆分后的组件及依赖生命周期钩子的 composables |

> 兼容性说明：安装阶段将校验与 `vite@8.4.0` 匹配的 `vitest` 主版本（预计 `vitest@4.x` 或兼容版本）；如出现 peerDependency 冲突将暂停汇报并确认版本，不盲目 `--force`。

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
