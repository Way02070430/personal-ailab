# 03 交付路线图与原子任务清单

> 状态：待用户 Review 确认  
> 依据文档：[01-requirements.md](01-requirements.md)、[02-architecture.md](02-architecture.md)  
> 执行纪律：阶段三每轮**仅完成 1 个原子任务**；严格遵守 Red → Green → Refactor；每个任务改动文件 **≤ 3 个**且独立可测；完成后提供 Conventional Commits 建议并等待确认。

---

## 任务总览

| 阶段 | 任务编号 | 目标摘要 | 对应验收标准 |
| --- | --- | --- | --- |
| Phase 1：后端重构（`backend/`） | T01 ~ T06 | 拆分 `auth.py` 与 `app.py` 为扁平模块、修复静默吞异常、补强单测 | AC-2、AC-6 |
| Phase 2：前端重构（`frontend/`） | T07 ~ T14 | 引入 Vitest、强类型 `api.ts`、拆分 `App.vue`、格式化 CSS、补强单测 | AC-3、AC-4、AC-6 |
| Phase 3：脚本重构（`scripts/`） | T15 ~ T22 | 抽取共享进程停止模块、拆分超长 `main()`、补入口保护与脚本单测 | AC-5、AC-6 |
| Phase 4：CUDA 与终验（`labs/`） | T23 ~ T24 | 拆分 `access.cu` 主函数、`nvcc` 编译校验、全仓门禁复验与经验沉淀 | AC-1 ~ AC-7 |

---

## Phase 1：后端重构与单测补强（`backend/`）

> 后端测试统一在 WSL venv 执行：`"$HOME/.venvs/personal-qwen/bin/python" -m pytest backend/tests -q`

- [ ] **T01：拆分 `backend/auth_store.py` 并保持 `backend/auth.py` 兼容导出**
  - **改动文件（3）**：`backend/auth_store.py`（新建）、`backend/auth.py`（修改）、`backend/tests/test_refactor_units.py`（新建）
  - **TDD 闭环**：先在 `test_refactor_units.py` 编写针对 `backend.auth_store` 的失败单测（密码哈希/校验、短密码拒收、限速与会话撤销）确认 Red → 抽取 `AuthStore` 及密码工具函数（每函数 ≤ 50 行）并在 `backend/auth.py` re-export 实现 Green → 运行全量 `pytest` 确认无回归。
  - **建议 Commit**：`refactor(auth): extract auth_store module with unit tests`

- [ ] **T02：拆分 `backend/auth_middleware.py` 并精简 `auth_router`**
  - **改动文件（3）**：`backend/auth_middleware.py`（新建）、`backend/auth.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先补充针对 `backend.auth_middleware.AuthMiddleware` 的失败单测（跨站 Origin 拦截、非 JSON 写请求 415、安全头注入）确认 Red → 拆分 `AuthMiddleware`（拆为 ≤ 50 行子方法）并精简 `auth_router`（≤ 50 行）实现 Green → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(auth): extract auth_middleware and simplify auth_router`

- [ ] **T03：拆分 `backend/media.py`（图片校验落盘、提示词与视觉问答判定）**
  - **改动文件（3）**：`backend/media.py`（新建）、`backend/app.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先编写针对 `backend.media` 的失败单测（合法/非法 Data URI、视觉能力直答正则匹配本地与云端分支、历史消息组装）确认 Red → 抽取 `save_image`、`build_system_prompt`、`model_messages`、`match_vision_capability_reply`（每函数 ≤ 50 行）并在 `app.py` 保留兼容导出 → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(backend): extract media and prompt helpers`

- [ ] **T04：拆分 `backend/runtime.py` 并消除本地探测静默吞异常**
  - **改动文件（3）**：`backend/runtime.py`（新建）、`backend/app.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先编写失败单测断言本地 `/health` 探测异常时记录 `personal_qwen.runtime` 的 `WARNING` 日志并降级返回 `online=False`，以及云端成员输出上限裁剪与连接探测 → 实现 `backend/runtime.py` 替换原 `app.py` L217 空 `except: pass` → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(backend): extract runtime probes and log degraded status errors`

- [ ] **T05：拆分 `backend/generation.py`（`GenerationManager` 流式生成与并发控制）**
  - **改动文件（3）**：`backend/generation.py`（新建）、`backend/app.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先编写针对 `backend.generation` 的失败单测（`sse_event` 编码、指标构造、错误日志输出与管理器取消流程）确认 Red → 将原 `chat`（162 行）与 `run_generation`（95 行）拆分为 `GenerationManager` 内单职责方法（均 ≤ 50 行）并在 `app.py` 接入 → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(backend): extract GenerationManager streaming service`

- [ ] **T06：拆分 `backend/routes.py` 并精简 `backend/app.py` 应用工厂**
  - **改动文件（3）**：`backend/routes.py`（新建）、`backend/app.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先编写针对 `backend.routes.create_api_router` 及后端全模块 AST 质量门禁（每函数 ≤ 50 行、零空 `except: pass`）的失败测试确认 Red → 抽出路由至 `backend/routes.py` 并将 `create_app` 精简至 ≤ 50 行 → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(backend): extract api router and slim create_app factory`

---

## Phase 2：前端测试体系、模块化重构与样式格式化（`frontend/`）

> 前端校验统一在 `frontend/` 执行：`npm test` 与 `npm run build`

- [ ] **T07：引入已审批的前端 Vitest 测试开发依赖与配置**
  - **改动文件（3）**：`frontend/package.json`（修改，添加 `vitest`、`happy-dom`、`@vue/test-utils` 至 `devDependencies`）、`frontend/package-lock.json`（由 `npm install` 更新）、`frontend/vitest.config.ts`（新建）
  - **验证闭环**：校验与 `vite@8.4.0` 兼容安装无冲突；执行既有 `npm test`、`npx vitest --version` 与 `npm run build` 全部通过。
  - **建议 Commit**：`chore(frontend): configure vitest and happy-dom test tooling`

- [ ] **T08：迁移 `math.test.ts` 至 Vitest 并补齐 `markdown.test.ts`**
  - **改动文件（3）**：`frontend/package.json`（修改，`test` 切换为 `vitest run`）、`frontend/tests/math.test.ts`（修改，迁移断言至 Vitest，完整保留 5 项原有语义）、`frontend/tests/markdown.test.ts`（新建，覆盖 Markdown+KaTeX、DOMPurify 过滤高危标签与 24 条缓存淘汰）
  - **TDD 闭环**：确认迁移与新增断言精准覆盖 `src/markdown.ts` 行为，执行 `npm test` 与 `npm run build` 全绿。
  - **建议 Commit**：`test(frontend): migrate math tests to vitest and cover markdown sanitization`

- [ ] **T09：重构 `frontend/src/api.ts`（强类型 `SseEvent` 与显式错误读取）并补齐 `api.test.ts`**
  - **改动文件（2）**：`frontend/src/api.ts`（修改）、`frontend/tests/api.test.ts`（新建）
  - **TDD 闭环**：先在 `api.test.ts` 编写失败测试覆盖 `readErrorDetail`、`consumeSseBuffer`、401 派发 `qwen-session-expired`、非 JSON 错误告警、分片 SSE 拼接与断连抛错 → 重构 `api.ts` 拆分辅助函数（每函数 ≤ 50 行，移除 `data: any` 与静默 `.catch(() => ({}))`）→ `npm test && npm run build` 通过。
  - **建议 Commit**：`refactor(frontend): type SSE events and harden api error handling`

- [ ] **T10：抽取 `composables/useModelStatus.ts` 并补齐单测**
  - **改动文件（2）**：`frontend/src/composables/useModelStatus.ts`（新建）、`frontend/tests/useModelStatus.test.ts`（新建）
  - **TDD 闭环**：先编写失败单测覆盖本地/云端预算裁剪与持久化、状态文案、请求失败时 `console.warn` 日志与离线降级 → 实现 `useModelStatus.ts`（每函数 ≤ 50 行）→ `npm test && npm run build` 通过。
  - **建议 Commit**：`refactor(frontend): extract useModelStatus composable with unit tests`

- [ ] **T11：抽取 `composables/useChatSession.ts` 并补齐单测**
  - **改动文件（2）**：`frontend/src/composables/useChatSession.ts`（新建）、`frontend/tests/useChatSession.test.ts`（新建）
  - **TDD 闭环**：先编写失败单测覆盖流式 token 缓冲刷新、停止生成、重命名/删除确认、图片校验、Markdown 导出及列表刷新失败时记录 `console.warn` → 实现 `useChatSession.ts`（每函数 ≤ 50 行，零静默 `catch`）→ `npm test && npm run build` 通过。
  - **建议 Commit**：`refactor(frontend): extract useChatSession composable with unit tests`

- [ ] **T12：抽取 `ChatSidebar.vue`、`ChatMessageList.vue` 与 `ChatComposer.vue` 子组件**
  - **改动文件（3）**：`frontend/src/components/ChatSidebar.vue`（新建）、`frontend/src/components/ChatMessageList.vue`（新建）、`frontend/src/components/ChatComposer.vue`（新建）
  - **验证闭环**：定义清晰 Props/Emits 契约并保持现有 CSS 类名与无障碍属性 100% 一致；执行 `npm run build`（`vue-tsc --noEmit && vite build`）验证类型与模板编译零错误。
  - **建议 Commit**：`refactor(frontend): extract sidebar, message list, and composer components`

- [ ] **T13：重构 `frontend/src/App.vue` 接入 composables 与子组件并补组件单测**
  - **改动文件（2）**：`frontend/src/App.vue`（修改）、`frontend/tests/app.test.ts`（新建）
  - **TDD 闭环**：先编写针对 `App.vue` 挂载、初始拉取会话/状态、快捷键 `Escape` 关闭弹窗与事件编排的测试 → 重构 `App.vue` 接入 `useModelStatus`、`useChatSession` 与三个子组件（消除全部静默 `catch`，每函数 ≤ 50 行）→ `npm test && npm run build` 全绿。
  - **建议 Commit**：`refactor(frontend): slim App.vue using composables and child components`

- [ ] **T14：无损格式化 `frontend/src/style.css` 与 `frontend/src/auth.css`**
  - **改动文件（2）**：`frontend/src/style.css`（修改）、`frontend/src/auth.css`（修改）
  - **验证闭环**：将压缩单行 CSS 还原为标准多行可读格式（确认无超长多规则压缩行，并对比所有选择器/声明无丢失），执行 `npm test && npm run build` 验证构建通过。
  - **建议 Commit**：`style(frontend): format compressed style.css and auth.css for readability`

---

## Phase 3：运维与验证脚本整理及单测补强（`scripts/`）

> 脚本测试统一通过 WSL `pytest backend/tests -q` 执行

- [ ] **T15：抽取 `scripts/process_control.py` 并建立 `backend/tests/test_scripts.py`**
  - **改动文件（2）**：`scripts/process_control.py`（新建）、`backend/tests/test_scripts.py`（新建）
  - **TDD 闭环**：先在 `test_scripts.py` 编写针对 `stop_verified_process` 的 5 条路径失败测试（无 PID 文件、已退出清理 PID、身份不匹配拒绝误杀、SIGTERM 正常退出、等待超时报错）确认 Red → 实现 `scripts/process_control.py`（每函数 ≤ 50 行）→ WSL `pytest` 全绿。
  - **建议 Commit**：`refactor(scripts): extract shared process_control helper with tests`

- [ ] **T16：重构 `stop-platform.py`、`stop-qwen.py`、`stop-ecs-links.py` 复用 `process_control`**
  - **改动文件（3）**：`scripts/stop-platform.py`（修改）、`scripts/stop-qwen.py`（修改）、`scripts/stop-ecs-links.py`（修改）
  - **验证闭环**：三个脚本统一委托 `process_control.stop_verified_process` 并补齐 `main()` + `if __name__ == "__main__":` 保护，保持 CLI 参数与提示语义不变；执行 WSL `pytest` 通过。
  - **建议 Commit**：`refactor(scripts): reuse process_control across stop scripts`

- [ ] **T17：重构 `scripts/backup-platform.py` 拆分超长 `main()` 并补单测**
  - **改动文件（2）**：`scripts/backup-platform.py`（修改）、`backend/tests/test_scripts.py`（修改）
  - **TDD 闭环**：先在 `test_scripts.py` 编写针对 `create_snapshot` 拆分辅助及符号链接防御的失败单测确认 Red → 拆分 `backup-platform.py` 的 51 行 `main()` 为单一职责函数（均 ≤ 50 行，保留 `read_db`/`digest`/`inspect`/`verify`）→ WSL `pytest backend/tests/test_backup.py backend/tests/test_scripts.py` 全绿。
  - **建议 Commit**：`refactor(scripts): decompose backup-platform main into modular helpers`

- [ ] **T18：重构 `scripts/benchmark-inference.py` 拆分 118 行 `main()` 并补单测**
  - **改动文件（2）**：`scripts/benchmark-inference.py`（修改）、`backend/tests/test_scripts.py`（修改）
  - **TDD 闭环**：先在 `test_scripts.py` 编写针对 `parse_args` 边界校验、`probe_health_rtt` 与 `run_completion` 流式解析的失败单测确认 Red → 将 118 行 `main()` 拆分为 ≤ 50 行单一职责函数 → WSL `pytest` 全绿。
  - **建议 Commit**：`refactor(scripts): decompose benchmark-inference main and add unit tests`

- [ ] **T19：为平台验收脚本补齐 `main()` 入口保护（批 1）**
  - **改动文件（3）**：`scripts/check-cloud.py`（修改）、`scripts/check-ecs-platform.py`（修改）、`scripts/check-platform.py`（修改）
  - **验证闭环**：封装顶层逻辑至 `main()`（单函数 ≤ 50 行），补齐 `if __name__ == "__main__":`，保持命令行行为不变；确认模块可无副作用导入且 WSL `pytest` 通过。
  - **建议 Commit**：`refactor(scripts): add main entry guards to platform check scripts`

- [ ] **T20：为模型与打包脚本补齐 `main()` 入口保护（批 2）**
  - **改动文件（3）**：`scripts/check-qwen.py`（修改）、`scripts/check-long-output.py`（修改）、`scripts/package-ecs.py`（修改）
  - **验证闭环**：封装顶层逻辑至 `main()`（单函数 ≤ 50 行），补齐 `if __name__ == "__main__":`，保持 CLI 行为与打包输出结构不变；确认可无副作用导入且 WSL `pytest` 通过。
  - **建议 Commit**：`refactor(scripts): add main entry guards to model check and packaging scripts`

- [ ] **T21：为账号、密钥与预览脚本补齐 `main()` 入口保护（批 3）**
  - **改动文件（3）**：`scripts/manage-accounts.py`（修改）、`scripts/configure-cloud-key.py`（修改）、`scripts/preview-accounts.py`（修改）
  - **验证闭环**：补齐 `main()` 与 `if __name__ == "__main__":`（每函数 ≤ 50 行），**严格保证 `manage-accounts.py` 与 `configure-cloud-key.py` 不引入其他 `scripts/` 依赖以兼容 `Dockerfile`**；确认无副作用导入且 WSL `pytest` 通过。
  - **建议 Commit**：`refactor(scripts): add main entry guards to account and key scripts`

- [ ] **T22：补充全量脚本无副作用导入、AST 质量门禁与 Shell/PS1 严格模式测试**
  - **改动文件（1）**：`backend/tests/test_scripts.py`（修改）
  - **TDD 闭环**：新增自动化断言覆盖 `scripts/` 全部 `.py` 文件（无副作用导入、函数 ≤ 50 行、零空 `except: pass`、可执行脚本含 `__main__` 守卫）、全部 `.sh` 含 `set -euo pipefail`、全部 `.ps1` 含 `$ErrorActionPreference = 'Stop'`；运行 WSL `pytest` 全绿。
  - **建议 Commit**：`test(scripts): enforce import safety, function size, and strict shell guards`

---

## Phase 4：CUDA 实验整理与全仓最终验收（`labs/` & 终验）

- [ ] **T23：拆分 `labs/cuda-memory/access.cu` 主函数并执行 `nvcc` 编译校验**
  - **改动文件（1）**：`labs/cuda-memory/access.cu`（修改）
  - **验证闭环**：将 68 行 `main()` 拆分为 `ensure_vram_headroom`、`make_initial_host_data`、`verify_host_output`、`benchmark_single_layout`、`print_json_report` 与精简 `main()`（每函数 ≤ 50 行），保持 RAII、全元素验证与 JSON 字段不变；在 WSL 下用 `nvcc` 执行语法与编译校验。
  - **建议 Commit**：`refactor(labs): decompose cuda memory benchmark main into focused helpers`

- [ ] **T24：全仓验收门禁复验与 `GEMINI.md` 经验沉淀更新**
  - **改动文件（2）**：`GEMINI.md`（修改，补充 `Dockerfile` 扁平模块与容器脚本独立约束等经验沉淀）、`docs/03-roadmap.md`（修改，记录全部任务验收结果）
  - **验证闭环**：依次执行后端全量 `pytest`、前端 `npm test` + `npm run build`、全仓函数长度/空异常/CSS 可读性扫描及 `git status` 检查（确认未删除任何既有 `docs/*.md`、`PROGRESS.md` 或 `reports/`），输出最终验收报告。
  - **建议 Commit**：`docs(rules): record refactoring lessons and final verification evidence`
