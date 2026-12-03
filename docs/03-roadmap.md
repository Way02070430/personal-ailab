# 03 交付路线图与原子任务清单

> 状态：Phase 1 ~ Phase 7（含 FR-1 ~ FR-10）均已完成并实测通过  
> 依据文档：[01-requirements.md](01-requirements.md)、[02-architecture.md](02-architecture.md)  
> 执行纪律：后续迭代遵循 `.agents/rules/sdd-tdd-workflow.md` 的分级评审与风险门禁机制；在内部保持小步 TDD（Red → Green → Refactor）连续推进，交付单元完成后统一汇报实测结果与 Conventional Commits 建议。

---

## 任务总览

| 阶段 | 任务编号 | 目标摘要 | 对应验收标准 |
| --- | --- | --- | --- |
| Phase 1：后端重构（`backend/`） | T01 ~ T06 | 拆分 `auth.py` 与 `app.py` 为扁平模块、修复静默吞异常、补强单测 | AC-2、AC-6 |
| Phase 2：前端重构（`frontend/`） | T07 ~ T14 | 引入 Vitest、强类型 `api.ts`、拆分 `App.vue`、格式化 CSS、补强单测 | AC-3、AC-4、AC-6 |
| Phase 2B：前端美化（`frontend/`） | T14a ~ T14z | 主题与设计令牌、AI Lab 品牌、布局与手机端、代码高亮与复制、粘贴/拖拽图片、统一弹窗、快捷键、登录页 | AC-8 ~ AC-12 |
| Phase 3：脚本重构（`scripts/`） | T15 ~ T22 | 抽取共享进程停止模块、拆分超长 `main()`、补入口保护与脚本单测 | AC-5、AC-6 |
| Phase 4：CUDA 与终验（`labs/`） | T23 ~ T24 | 拆分 `access.cu` 主函数、`nvcc` 编译校验、全仓门禁复验与经验沉淀 | AC-1 ~ AC-7 |
| Phase 5：公网上线与 ICP 展示（FR-8） | T25 ~ T29 | ICP 备案页脚组件、登录页与侧边栏接入、`www` 跳转与公网验收脚本、ECS 备份升级与全量实测 | AC-13 ~ AC-16 |
| Phase 6：取消输出上限与成员云端配额（FR-9） | T30 ~ T34 | 后端/本地配置取消上限与成员配额、前端不限输出交互、全量测试与 ECS 备份升级及线上配置同步 | AC-17 ~ AC-20 |
| Phase 7：开放新用户自助注册与 10 名额管控（FR-10） | T35 ~ T40 | 后端原子名额/限速/注册接口与管理接口、前端注册与名额管控界面、文档更新与 ECS 备份升级实测 | AC-21 ~ AC-24 |

---

## Phase 1：后端重构与单测补强（`backend/`）

> 后端测试统一在 WSL venv 执行：`"$HOME/.venvs/personal-qwen/bin/python" -m pytest backend/tests -q`

- [x] **T01：拆分 `backend/auth_store.py` 并保持 `backend/auth.py` 兼容导出**
  - **改动文件（3）**：`backend/auth_store.py`（新建）、`backend/auth.py`（修改）、`backend/tests/test_refactor_units.py`（新建）
  - **TDD 闭环**：先在 `test_refactor_units.py` 编写针对 `backend.auth_store` 的失败单测（密码哈希/校验、短密码拒收、限速与会话撤销）确认 Red → 抽取 `AuthStore` 及密码工具函数（每函数 ≤ 50 行）并在 `backend/auth.py` re-export 实现 Green → 运行全量 `pytest` 确认无回归。
  - **建议 Commit**：`refactor(auth): extract auth_store module with unit tests`

- [x] **T02：拆分 `backend/auth_middleware.py` 并精简 `auth_router`**
  - **改动文件（3）**：`backend/auth_middleware.py`（新建）、`backend/auth.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先补充针对 `backend.auth_middleware.AuthMiddleware` 的失败单测（跨站 Origin 拦截、非 JSON 写请求 415、安全头注入）确认 Red → 拆分 `AuthMiddleware`（拆为 ≤ 50 行子方法）并精简 `auth_router`（≤ 50 行）实现 Green → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(auth): extract auth_middleware and simplify auth_router`

- [x] **T03：拆分 `backend/media.py`（图片校验落盘、提示词与视觉问答判定）**
  - **改动文件（3）**：`backend/media.py`（新建）、`backend/app.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先编写针对 `backend.media` 的失败单测（合法/非法 Data URI、视觉能力直答正则匹配本地与云端分支、历史消息组装）确认 Red → 抽取 `save_image`、`build_system_prompt`、`model_messages`、`match_vision_capability_reply`（每函数 ≤ 50 行）并在 `app.py` 保留兼容导出 → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(backend): extract media and prompt helpers`

- [x] **T04：拆分 `backend/runtime.py` 并消除本地探测静默吞异常**
  - **改动文件（3）**：`backend/runtime.py`（新建）、`backend/app.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先编写失败单测断言本地 `/health` 探测异常时记录 `personal_qwen.runtime` 的 `WARNING` 日志并降级返回 `online=False`，以及云端成员输出上限裁剪与连接探测 → 实现 `backend/runtime.py` 替换原 `app.py` L217 空 `except: pass` → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(backend): extract runtime probes and log degraded status errors`

- [x] **T05：拆分 `backend/generation.py`（`GenerationManager` 流式生成与并发控制）**
  - **改动文件（3）**：`backend/generation.py`（新建）、`backend/app.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先编写针对 `backend.generation` 的失败单测（`sse_event` 编码、指标构造、错误日志输出与管理器取消流程）确认 Red → 将原 `chat`（162 行）与 `run_generation`（95 行）拆分为 `GenerationManager` 内单职责方法（均 ≤ 50 行）并在 `app.py` 接入 → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(backend): extract GenerationManager streaming service`

- [x] **T06：拆分 `backend/routes.py` 并精简 `backend/app.py` 应用工厂**
  - **改动文件（3）**：`backend/routes.py`（新建）、`backend/app.py`（修改）、`backend/tests/test_refactor_units.py`（修改）
  - **TDD 闭环**：先编写针对 `backend.routes.create_api_router` 及后端全模块 AST 质量门禁（每函数 ≤ 50 行、零空 `except: pass`）的失败测试确认 Red → 抽出路由至 `backend/routes.py` 并将 `create_app` 精简至 ≤ 50 行 → 全量 `pytest` 通过。
  - **建议 Commit**：`refactor(backend): extract api router and slim create_app factory`

---

## Phase 2：前端测试体系、模块化重构与样式格式化（`frontend/`）

> 前端校验统一在 `frontend/` 执行：`npm test` 与 `npm run build`

- [x] **T07：引入已审批的前端 Vitest 测试开发依赖与配置**
  - **改动文件（3）**：`frontend/package.json`（修改，以精确版本添加 `vitest@5.1.2`、`happy-dom@21.0.4`、`@vue/test-utils@2.6.0` 至 `devDependencies`）、`frontend/package-lock.json`（由 `npm install` 更新）、`frontend/vitest.config.ts`（新建）
  - **验证闭环**：校验与 `vite@8.4.0` 兼容安装无冲突；执行既有 `npm test`、`npx vitest --version` 与 `npm run build` 全部通过。
  - **建议 Commit**：`chore(frontend): configure vitest and happy-dom test tooling`

- [x] **T08：迁移 `math.test.ts` 至 Vitest 并补齐 `markdown.test.ts`**
  - **改动文件（3）**：`frontend/package.json`（修改，`test` 切换为 `vitest run`）、`frontend/tests/math.test.ts`（修改，迁移断言至 Vitest，完整保留 5 项原有语义）、`frontend/tests/markdown.test.ts`（新建，覆盖 Markdown+KaTeX、DOMPurify 过滤高危标签与 24 条缓存淘汰）
  - **TDD 闭环**：确认迁移与新增断言精准覆盖 `src/markdown.ts` 行为，执行 `npm test` 与 `npm run build` 全绿。
  - **建议 Commit**：`test(frontend): migrate math tests to vitest and cover markdown sanitization`

- [x] **T09：重构 `frontend/src/api.ts`（强类型 `SseEvent` 与显式错误读取）并补齐 `api.test.ts`**
  - **改动文件（2）**：`frontend/src/api.ts`（修改）、`frontend/tests/api.test.ts`（新建）
  - **TDD 闭环**：先在 `api.test.ts` 编写失败测试覆盖 `readErrorDetail`、`consumeSseBuffer`、401 派发 `qwen-session-expired`、非 JSON 错误告警、分片 SSE 拼接与断连抛错 → 重构 `api.ts` 拆分辅助函数（每函数 ≤ 50 行，移除 `data: any` 与静默 `.catch(() => ({}))`）→ `npm test && npm run build` 通过。
  - **建议 Commit**：`refactor(frontend): type SSE events and harden api error handling`

- [x] **T10：抽取 `composables/useModelStatus.ts` 并补齐单测**
  - **改动文件（2）**：`frontend/src/composables/useModelStatus.ts`（新建）、`frontend/tests/useModelStatus.test.ts`（新建）
  - **TDD 闭环**：先编写失败单测覆盖本地/云端预算裁剪与持久化、状态文案、请求失败时 `console.warn` 日志与离线降级 → 实现 `useModelStatus.ts`（每函数 ≤ 50 行）→ `npm test && npm run build` 通过。
  - **建议 Commit**：`refactor(frontend): extract useModelStatus composable with unit tests`

- [x] **T11：抽取 `composables/useChatSession.ts` 并补齐单测**
  - **改动文件（2）**：`frontend/src/composables/useChatSession.ts`（新建）、`frontend/tests/useChatSession.test.ts`（新建）
  - **TDD 闭环**：先编写失败单测覆盖流式 token 缓冲刷新、停止生成、重命名/删除确认、图片校验、Markdown 导出及列表刷新失败时记录 `console.warn` → 实现 `useChatSession.ts`（每函数 ≤ 50 行，零静默 `catch`）→ `npm test && npm run build` 通过。
  - **建议 Commit**：`refactor(frontend): extract useChatSession composable with unit tests`

- [x] **T12：抽取 `ChatSidebar.vue`、`ChatMessageList.vue` 与 `ChatComposer.vue` 子组件**
  - **改动文件（3）**：`frontend/src/components/ChatSidebar.vue`（新建）、`frontend/src/components/ChatMessageList.vue`（新建）、`frontend/src/components/ChatComposer.vue`（新建）
  - **验证闭环**：定义清晰 Props/Emits 契约并保持现有 CSS 类名与无障碍属性 100% 一致；执行 `npm run build`（`vue-tsc --noEmit && vite build`）验证类型与模板编译零错误。
  - **建议 Commit**：`refactor(frontend): extract sidebar, message list, and composer components`

- [x] **T13：重构 `frontend/src/App.vue` 接入 composables 与子组件并补组件单测**
  - **改动文件（2）**：`frontend/src/App.vue`（修改）、`frontend/tests/app.test.ts`（新建）
  - **TDD 闭环**：先编写针对 `App.vue` 挂载、初始拉取会话/状态、快捷键 `Escape` 关闭弹窗与事件编排的测试 → 重构 `App.vue` 接入 `useModelStatus`、`useChatSession` 与三个子组件（消除全部静默 `catch`，每函数 ≤ 50 行）→ `npm test && npm run build` 全绿。
  - **建议 Commit**：`refactor(frontend): slim App.vue using composables and child components`

- [x] **T14：无损格式化 `frontend/src/style.css` 与 `frontend/src/auth.css`**
  - **改动文件（2）**：`frontend/src/style.css`（修改）、`frontend/src/auth.css`（修改）
  - **验证闭环**：将压缩单行 CSS 还原为标准多行可读格式（确认无超长多规则压缩行，并对比所有选择器/声明无丢失），执行 `npm test && npm run build` 验证构建通过。
  - **建议 Commit**：`style(frontend): format compressed style.css and auth.css for readability`
  - **附加动作**：记录本任务完成时 `npm run build` 输出的 JS gzip 总量，写入任务汇报，作为 NFR-6 体积基线。

---

## Phase 2B：前端视觉美化与体验增强（`frontend/`，FR-7）

> 前置：T07–T14 全部完成且 `npm test && npm run build` 全绿。
> 校验命令：Windows PowerShell 下 `frontend/` 目录执行 `npm test` 与 `npm run build`（Node.js 仅装在 Windows 侧）。
> 样式迁移方式：`style.css` 顶部逐步加入 `@import './styles/*.css'`，每个任务把一个区域的旧规则从 `style.css` 移出、改用令牌重写；`T14z` 完成后 `style.css` 只剩 `@import`。`styleTokens.test.ts` 自动扫描 `styles/` 下所有新文件，未迁移文件用一份只减不增的“待迁移清单”豁免。
> 纯样式任务以 `npm test && npm run build` 及静态扫描为验证闭环；含逻辑的任务严格执行 Red → Green → Refactor。

### 2B-1 主题与令牌基础

- [x] **T14a：主题纯函数 `theme.ts`**
  - **改动文件（2）**：`frontend/src/theme.ts`（新建）、`frontend/tests/theme.test.ts`（新建）
  - **TDD 闭环**：先写失败测试覆盖 `readThemePreference`（缺失/非法值回退 `system`）、`writeThemePreference`、`resolveTheme` 四种组合、`applyTheme` 设置 `data-theme` 与 `color-scheme` → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): add theme preference helpers`

- [x] **T14b：`useTheme` 组合函数与挂载前初始化**
  - **改动文件（3）**：`frontend/src/composables/useTheme.ts`（新建）、`frontend/src/main.ts`（修改，挂载前调用 `initTheme(window)`）、`frontend/tests/theme.test.ts`（修改，只追加用例）
  - **TDD 闭环**：先追加失败用例：`setPreference` 持久化并更新 `<html data-theme>`、跟随系统时模拟 `matchMedia` change 事件后主题随之切换、作用域销毁后移除监听、`initTheme` 返回解析结果 → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): add useTheme composable and early theme init`

- [x] **T14c：设计令牌 `tokens.css` 与令牌静态门禁**
  - **改动文件（3）**：`frontend/tests/styleTokens.test.ts`（新建）、`frontend/src/styles/tokens.css`（新建）、`frontend/src/style.css`（修改，顶部加入 `@import './styles/tokens.css'`）
  - **TDD 闭环**：先写失败测试：`tokens.css` 在 `:root`、`:root[data-theme='dark']`、`@media (prefers-color-scheme: dark)` 三处都定义 §4.5.3 规定的全部必需令牌；`styles/` 下除 `tokens.css` 外无十六进制色值；待迁移清单初始为 `['auth.css']`（`style.css` 位于 `styles/` 外，在 T14z 单独断言）→ 编写令牌（含旧变量别名，浅色取值与现状一致，零视觉变化）→ 全量绿灯。
  - **建议 Commit**：`style(frontend): introduce design tokens with light and dark themes`

- [x] **T14d：基础样式层 `base.css`**
  - **改动文件（2）**：`frontend/src/styles/base.css`（新建）、`frontend/src/style.css`（修改，移出 reset/排版/通用按钮输入规则）
  - **验证闭环**：reset、排版、`:focus-visible` 焦点环、滚动条、`prefers-reduced-motion`、通用按钮/输入框全部用令牌编写；`styleTokens.test.ts` 自动覆盖新文件；`npm test && npm run build` 通过。
  - **建议 Commit**：`style(frontend): add tokenized base layer with focus and motion rules`

### 2B-2 品牌、布局与头像菜单

- [x] **T14e：品牌常量与 `BrandMark` 组件**
  - **改动文件（3）**：`frontend/src/brand.ts`（新建）、`frontend/src/components/BrandMark.vue`（新建）、`frontend/tests/BrandMark.test.ts`（新建）
  - **TDD 闭环**：先写失败测试：渲染文字为 `BRAND_NAME`（`AI Lab`）、`withText=false` 时只有图形且有 `aria-label`、`size` 映射到对应 class → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): add AI Lab brand constants and BrandMark`

- [x] **T14f：布局样式 `layout.css` 与侧边栏品牌更新**
  - **改动文件（3）**：`frontend/src/styles/layout.css`（新建）、`frontend/src/style.css`（修改）、`frontend/src/components/ChatSidebar.vue`（修改，品牌区改用 `BrandMark`）
  - **验证闭环**：workspace/侧边栏/顶栏按 §4.5.6 三档断点重写，含 `100dvh`、安全区、手机端抽屉与遮罩、40px 命中区域、`@media (hover: hover)`；`npm test && npm run build` 通过。
  - **建议 Commit**：`style(frontend): redesign layout with responsive drawer and AI Lab brand`

- [x] **T14g：`UserMenu` 与 `ThemeSwitch` 组件**
  - **改动文件（3）**：`frontend/src/components/UserMenu.vue`（新建）、`frontend/src/components/ThemeSwitch.vue`（新建）、`frontend/tests/UserMenu.test.ts`（新建）
  - **TDD 闭环**：先写失败测试：仅管理员可见“账号管理”；点击各项分别触发 `open-accounts`/`password`/`logout`/`open-shortcuts`；`ThemeSwitch` 为 `role="radiogroup"`，选中项 `aria-checked="true"`，点击触发 `update:theme`；`Escape` 与点击外部关闭菜单 → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): add user menu with theme switch`

- [x] **T14h：接入头像菜单、主题与手机端滚动锁定**
  - **改动文件（3）**：`frontend/src/components/ChatSidebar.vue`（修改，账号按钮区换成 `UserMenu`）、`frontend/src/App.vue`（修改，接入 `useTheme`；手机端抽屉打开时锁定 `body` 滚动，关闭/卸载时恢复）、`frontend/tests/app.test.ts`（修改，只追加用例）
  - **TDD 闭环**：先追加失败用例：从侧边栏切换主题后 `<html data-theme>` 更新；窄屏打开抽屉时 `body` 不可滚动，关闭后恢复；`logout`/`password` 事件仍经 `App` 向 `AuthGate` 透传（接口不变）→ 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): wire user menu, theme switching, and drawer scroll lock`

### 2B-3 消息区、Markdown 与代码块

- [x] **T14i：消息区样式 `chat.css` 与助手头像品牌更新**
  - **改动文件（3）**：`frontend/src/styles/chat.css`（新建）、`frontend/src/style.css`（修改）、`frontend/src/components/ChatMessageList.vue`（修改，欢迎页标识与助手头像改用 `BrandMark`）
  - **验证闭环**：欢迎页、快捷卡片、用户气泡、助手回答、指标底栏、加载与思考动画用令牌重写，限制最大阅读宽度；`npm test && npm run build` 通过。
  - **建议 Commit**：`style(frontend): polish welcome screen and message layout`

- [x] **T14j：引入 `highlight.js@11.12.0`**
  - **改动文件（2）**：`frontend/package.json`（修改，`dependencies` 精确版本）、`frontend/package-lock.json`（由 `npm install` 更新）
  - **验证闭环**：安装无 peer 冲突；`npm test && npm run build` 通过（此时尚未导入，产物体积不变）。
  - **建议 Commit**：`build(frontend): add highlight.js for code block highlighting`

- [x] **T14k：代码高亮封装 `highlight.ts`**
  - **改动文件（2）**：`frontend/src/highlight.ts`（新建）、`frontend/tests/highlight.test.ts`（新建）
  - **TDD 闭环**：先写失败测试：已注册语言输出含 `hljs-` token 的 HTML；语言别名（`py`、`ts`、`sh`）可识别；未知/缺省语言返回转义后纯文本且 `language` 为 `text`；输入中的 `<script>` 被转义 → 实现（只用 `lib/core` + 按需注册，不开自动检测）→ 全量绿灯。
  - **建议 Commit**：`feat(frontend): add highlight.js core wrapper with curated languages`

- [x] **T14l：Markdown 代码块渲染器**
  - **改动文件（2）**：`frontend/src/markdown.ts`（修改）、`frontend/tests/markdownCode.test.ts`（新建）
  - **TDD 闭环**：先写失败测试：代码块输出 §4.5.4 规定结构（语言标签 + `data-code-copy` 按钮 + `pre > code`）；`highlight: false` 时不含 `hljs-` token、`true` 时含；同一内容两种模式缓存互不串用；代码块内 `onerror=` 等事件属性和 `<script>` 仍被清洗；KaTeX 公式不受影响 → 实现（`renderMarkdown` 第二参数可选，DOMPurify 配置不放宽）→ 全量绿灯，`markdown.test.ts` 既有断言不改。
  - **建议 Commit**：`feat(frontend): render code blocks with language label, copy button, and highlighting`

- [x] **T14m：Markdown 与代码块样式**
  - **改动文件（3）**：`frontend/src/styles/markdown.css`（新建）、`frontend/src/styles/code.css`（新建）、`frontend/src/style.css`（修改）
  - **验证闭环**：标题/列表/引用/表格/行内代码/链接/分割线及 KaTeX 深色适配；代码块标题栏、复制按钮、亮暗两套 `--hl-*` 配色、横向滚动；`npm test && npm run build` 通过。
  - **建议 Commit**：`style(frontend): style markdown content and highlighted code blocks`

- [x] **T14n：代码块复制交互与流式高亮开关**
  - **改动文件（2）**：`frontend/src/components/ChatMessageList.vue`（修改）、`frontend/tests/ChatMessageList.test.ts`（新建）
  - **TDD 闭环**：先写失败测试：点击 `[data-code-copy]` 把对应代码的 `textContent` 写入剪贴板（桩替身 `navigator.clipboard`），按钮文案变为“已复制”并在 1.8s 后恢复（假定时器）；剪贴板失败时触发提示而非静默；`streaming` 消息以 `highlight: false` 渲染，完成后以 `true` 渲染 → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): add code copy delegation and defer highlighting while streaming`

### 2B-4 输入区与图片附件

- [x] **T14o：图片附件模块 `attachments.ts`**
  - **改动文件（2）**：`frontend/src/attachments.ts`（新建）、`frontend/tests/attachments.test.ts`（新建）
  - **TDD 闭环**：先写失败测试：PNG/JPEG/WebP 通过、其他类型返回“请选择 PNG、JPEG 或 WebP 图片。”、超过 6MB 返回“图片请控制在 6MB 以内。”（文案与现状一致）；`readImageFile` 成功返回 Data URL、失败 reject 明确错误；`firstImageFromTransfer` 从剪贴板/拖拽数据中取第一张图片、无图片返回 `null` → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): extract shared image attachment validation`

- [x] **T14p：输入区样式与粘贴/拖拽**
  - **改动文件（3）**：`frontend/src/styles/composer.css`（新建）、`frontend/src/style.css`（修改）、`frontend/src/components/ChatComposer.vue`（修改，`paste`/`dragover`/`drop` 处理，拖拽悬停态，统一触发 `attach-file`）
  - **验证闭环**：输入区聚焦态、附件卡片、提示条、发送/停止状态过渡、拖拽高亮；手机端贴底与 16px 字号；`npm test && npm run build` 通过（交互逻辑在 T14q 由测试锁定）。
  - **建议 Commit**：`feat(frontend): polish composer and support paste and drag-drop images`

- [x] **T14q：统一附件入口**
  - **改动文件（3）**：`frontend/src/composables/useChatSession.ts`（修改，图片校验委托给 `attachments.ts`）、`frontend/src/App.vue`（修改，处理 `attach-file`）、`frontend/tests/app.test.ts`（修改，只追加用例）
  - **TDD 闭环**：先追加失败用例：在输入区派发带图片的 `paste`/`drop` 事件后出现附件预览；非法类型/超大图片弹出提示且不生成附件；模型不支持识图时附件按钮禁用且提示保留 → 实现 → 全量绿灯，`useChatSession.test.ts` 既有断言不改。
  - **建议 Commit**：`refactor(frontend): route all image attachments through shared validator`

### 2B-5 弹窗统一

- [x] **T14r：统一弹窗外壳 `ModalShell`**
  - **改动文件（2）**：`frontend/src/components/ModalShell.vue`（新建）、`frontend/tests/ModalShell.test.ts`（新建）
  - **TDD 闭环**：先写失败测试：`role="dialog"` + `aria-modal` + `aria-labelledby`；打开时焦点进入第一个可交互元素，关闭后焦点归还触发元素；点击遮罩与关闭按钮触发 `close`，点击内容区不触发；`footer` 插槽渲染 → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): add accessible ModalShell component`

- [x] **T14s：浮层样式 `overlays.css`**
  - **改动文件（2）**：`frontend/src/styles/overlays.css`（新建）、`frontend/src/style.css`（修改）
  - **验证闭环**：弹窗、手机端底部面板、下拉菜单、头像菜单、Toast 及进出场动效用令牌重写；`npm test && npm run build` 通过。
  - **建议 Commit**：`style(frontend): unify dialogs, menus, sheets, and toasts`

- [x] **T14t：模型设置、账号管理与确认框接入 `ModalShell`**
  - **改动文件（3）**：`frontend/src/ProviderSettings.vue`（修改）、`frontend/src/AccountManager.vue`（修改）、`frontend/src/App.vue`（修改，去掉外层 `.modal-overlay` 包裹，重命名/删除确认改用 `ModalShell`）
  - **验证闭环**：三个弹窗业务逻辑与 API 调用不变；`app.test.ts` 中既有 `Escape` 关闭弹窗等用例不改断言并通过；`npm test && npm run build` 通过。
  - **建议 Commit**：`refactor(frontend): host settings, accounts, and confirm dialogs in ModalShell`

### 2B-6 快捷键

- [x] **T14u：快捷键解析 `shortcuts.ts`**
  - **改动文件（2）**：`frontend/src/shortcuts.ts`（新建）、`frontend/tests/shortcuts.test.ts`（新建）
  - **TDD 闭环**：先写失败测试：Win `Ctrl+K`/Mac `⌘K` → `focus-search`；`Ctrl/⌘+Shift+O` → `new-chat`；`Ctrl/⌘+/` → `toggle-help`；`Escape` → `escape`；`isComposing` 时一律 `null`；Mac 下 `Ctrl+K` 不触发；`shortcutList` 按平台给出按键显示 → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): add keyboard shortcut resolver`

- [x] **T14v：`useShortcuts` 与快捷键帮助面板**
  - **改动文件（3）**：`frontend/src/composables/useShortcuts.ts`（新建）、`frontend/src/components/ShortcutHelp.vue`（新建，基于 `ModalShell`）、`frontend/tests/useShortcuts.test.ts`（新建）
  - **TDD 闭环**：先写失败测试：命中快捷键时调用对应处理函数并 `preventDefault`；未注册动作不拦截默认行为；作用域销毁后移除监听；帮助面板列出 `shortcutList` 全部条目 → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): add shortcut composable and help panel`

- [x] **T14w：在应用中接入快捷键**
  - **改动文件（3）**：`frontend/src/App.vue`（修改，用 `useShortcuts` 取代原 `Escape` 监听并接入帮助面板）、`frontend/src/components/ChatSidebar.vue`（修改，暴露 `focusSearch()`，窄屏下先打开抽屉再聚焦）、`frontend/tests/app.test.ts`（修改，只追加用例）
  - **TDD 闭环**：先追加失败用例：`Ctrl+K` 聚焦搜索框；`Ctrl+Shift+O` 新建对话；`Ctrl+/` 开关帮助面板；既有 `Escape` 用例继续通过 → 实现 → 全量绿灯。
  - **建议 Commit**：`feat(frontend): wire global keyboard shortcuts`

### 2B-7 登录页与收尾

- [x] **T14x：登录/改密页美化**
  - **改动文件（3）**：`frontend/src/auth.css`（修改，改用令牌）、`frontend/src/AuthGate.vue`（修改，套用 `BrandMark` 与统一表单样式，鉴权逻辑与对外接口不变）、`frontend/tests/styleTokens.test.ts`（修改，从待迁移清单移除 `auth.css`，只收紧不放宽）
  - **验证闭环**：`styleTokens.test.ts` 先因 `auth.css` 仍有十六进制色值而失败（Red）→ 改写样式后通过；`npm test && npm run build` 通过。
  - **建议 Commit**：`style(frontend): redesign sign-in and password screens with tokens`

- [x] **T14y：品牌更名收尾与源码扫描**
  - **改动文件（2）**：`frontend/index.html`（修改，`<title>` 改为 `AI Lab · 个人 AI 空间`，`theme-color` 亮/暗双值）、`frontend/tests/brand.test.ts`（新建）
  - **TDD 闭环**：先写 AC-8 源码扫描测试（`src/**/*.{ts,vue,css}` 与 `index.html` 不含旧品牌文案；`Qwen3.5-9B` 仍存在），确认因 `index.html` 旧标题而失败 → 修改 → 全量绿灯。
  - **建议 Commit**：`chore(frontend): complete AI Lab rebrand`

- [x] **T14z：样式入口收尾、移除旧变量别名与 FR-7 终验**
  - **改动文件（3）**：`frontend/src/style.css`（修改，只剩 `@import`）、`frontend/src/styles/tokens.css`（修改，删除 `--accent`/`--text`/`--muted`/`--line` 旧别名）、`frontend/tests/styleTokens.test.ts`（修改，追加断言：`style.css` 仅含 `@import`；全仓样式不再引用旧别名）
  - **TDD 闭环**：先追加失败断言 → 清理 → `npm test && npm run build` 全绿；复核 AC-6（函数 ≤ 50 行、零空 `catch`）、AC-11（FR-7 新增有效用例 ≥ 15）、NFR-6（JS gzip 相对 T14 基线增量 ≤ 60 KB）并在汇报中列出实测数值。
  - **建议 Commit**：`style(frontend): finalize style entry and retire legacy token aliases`

---

## Phase 3：运维与验证脚本整理及单测补强（`scripts/`）

> 脚本测试统一通过 WSL `pytest backend/tests -q` 执行

- [x] **T15：抽取 `scripts/process_control.py` 并建立 `backend/tests/test_scripts.py`**
  - **改动文件（2）**：`scripts/process_control.py`（新建）、`backend/tests/test_scripts.py`（新建）
  - **TDD 闭环**：先在 `test_scripts.py` 编写针对 `stop_verified_process` 的 5 条路径失败测试（无 PID 文件、已退出清理 PID、身份不匹配拒绝误杀、SIGTERM 正常退出、等待超时报错）确认 Red → 实现 `scripts/process_control.py`（每函数 ≤ 50 行）→ WSL `pytest` 全绿。
  - **建议 Commit**：`refactor(scripts): extract shared process_control helper with tests`

- [x] **T16：重构 `stop-platform.py`、`stop-qwen.py`、`stop-ecs-links.py` 复用 `process_control`**
  - **改动文件（3）**：`scripts/stop-platform.py`（修改）、`scripts/stop-qwen.py`（修改）、`scripts/stop-ecs-links.py`（修改）
  - **验证闭环**：三个脚本统一委托 `process_control.stop_verified_process` 并补齐 `main()` + `if __name__ == "__main__":` 保护，保持 CLI 参数与提示语义不变；执行 WSL `pytest` 通过。
  - **建议 Commit**：`refactor(scripts): reuse process_control across stop scripts`

- [x] **T17：重构 `scripts/backup-platform.py` 拆分超长 `main()` 并补单测**
  - **改动文件（2）**：`scripts/backup-platform.py`（修改）、`backend/tests/test_scripts.py`（修改）
  - **TDD 闭环**：先在 `test_scripts.py` 编写针对 `create_snapshot` 拆分辅助及符号链接防御的失败单测确认 Red → 拆分 `backup-platform.py` 的 51 行 `main()` 为单一职责函数（均 ≤ 50 行，保留 `read_db`/`digest`/`inspect`/`verify`）→ WSL `pytest backend/tests/test_backup.py backend/tests/test_scripts.py` 全绿。
  - **建议 Commit**：`refactor(scripts): decompose backup-platform main into modular helpers`

- [x] **T18：重构 `scripts/benchmark-inference.py` 拆分 118 行 `main()` 并补单测**
  - **改动文件（2）**：`scripts/benchmark-inference.py`（修改）、`backend/tests/test_scripts.py`（修改）
  - **TDD 闭环**：先在 `test_scripts.py` 编写针对 `parse_args` 边界校验、`probe_health_rtt` 与 `run_completion` 流式解析的失败单测确认 Red → 将 118 行 `main()` 拆分为 ≤ 50 行单一职责函数 → WSL `pytest` 全绿。
  - **建议 Commit**：`refactor(scripts): decompose benchmark-inference main and add unit tests`

- [x] **T19：为平台验收脚本补齐 `main()` 入口保护（批 1）**
  - **改动文件（3）**：`scripts/check-cloud.py`（修改）、`scripts/check-ecs-platform.py`（修改）、`scripts/check-platform.py`（修改）
  - **验证闭环**：封装顶层逻辑至 `main()`（单函数 ≤ 50 行），补齐 `if __name__ == "__main__":`，保持命令行行为不变；确认模块可无副作用导入且 WSL `pytest` 通过。
  - **建议 Commit**：`refactor(scripts): add main entry guards to platform check scripts`

- [x] **T20：为模型与打包脚本补齐 `main()` 入口保护（批 2）**
  - **改动文件（3）**：`scripts/check-qwen.py`（修改）、`scripts/check-long-output.py`（修改）、`scripts/package-ecs.py`（修改）
  - **验证闭环**：封装顶层逻辑至 `main()`（单函数 ≤ 50 行），补齐 `if __name__ == "__main__":`，保持 CLI 行为与打包输出结构不变；确认可无副作用导入且 WSL `pytest` 通过。
  - **建议 Commit**：`refactor(scripts): add main entry guards to model check and packaging scripts`

- [x] **T21：为账号、密钥与预览脚本补齐 `main()` 入口保护（批 3）**
  - **改动文件（3）**：`scripts/manage-accounts.py`（修改）、`scripts/configure-cloud-key.py`（修改）、`scripts/preview-accounts.py`（修改）
  - **验证闭环**：补齐 `main()` 与 `if __name__ == "__main__":`（每函数 ≤ 50 行），**严格保证 `manage-accounts.py` 与 `configure-cloud-key.py` 不引入其他 `scripts/` 依赖以兼容 `Dockerfile`**；确认无副作用导入且 WSL `pytest` 通过。
  - **建议 Commit**：`refactor(scripts): add main entry guards to account and key scripts`

- [x] **T22：补充全量脚本无副作用导入、AST 质量门禁与 Shell/PS1 严格模式测试**
  - **改动文件（1）**：`backend/tests/test_scripts.py`（修改）
  - **TDD 闭环**：新增自动化断言覆盖 `scripts/` 全部 `.py` 文件（无副作用导入、函数 ≤ 50 行、零空 `except: pass`、可执行脚本含 `__main__` 守卫）、全部 `.sh` 含 `set -euo pipefail`、全部 `.ps1` 含 `$ErrorActionPreference = 'Stop'`；运行 WSL `pytest` 全绿。
  - **建议 Commit**：`test(scripts): enforce import safety, function size, and strict shell guards`

---

## Phase 4：CUDA 实验整理与全仓最终验收（`labs/` & 终验）

- [x] **T23：拆分 `labs/cuda-memory/access.cu` 主函数并执行 `nvcc` 编译校验**
  - **改动文件（1）**：`labs/cuda-memory/access.cu`（修改）
  - **验证闭环**：将 68 行 `main()` 拆分为 `ensure_vram_headroom`、`make_initial_host_data`、`verify_host_output`、`benchmark_single_layout`、`print_json_report` 与精简 `main()`（每函数 ≤ 50 行），保持 RAII、全元素验证与 JSON 字段不变；在 WSL 下用 `nvcc` 执行语法与编译校验。
  - **建议 Commit**：`refactor(labs): decompose cuda memory benchmark main into focused helpers`

- [x] **T24：全仓验收门禁复验与 `GEMINI.md` 经验沉淀更新**
  - **改动文件（2）**：`GEMINI.md`（修改，补充 `Dockerfile` 扁平模块与容器脚本独立约束等经验沉淀）、`docs/03-roadmap.md`（修改，记录全部任务验收结果）
  - **验证闭环**：依次执行后端全量 `pytest`、前端 `npm test` + `npm run build`、全仓函数长度/空异常/CSS 可读性扫描及 `git status` 检查（确认未删除任何既有 `docs/*.md`、`PROGRESS.md` 或 `reports/`），输出最终验收报告。
  - **建议 Commit**：`docs(rules): record refactoring lessons and final verification evidence`

---

## 最终全仓验收实测证据（2026-11-30）

| 验收维度 | 实测命令 / 扫描范围 | 实测结果 | 对应标准 |
| --- | --- | --- | --- |
| 后端与脚本全量测试 | WSL venv `pytest backend/tests -q` | **60 passed**（原有 33 + 后端单测/AST 18 + 脚本单测/门禁 9） | AC-2、AC-5、AC-6 |
| 前端全量单测与构建 | `frontend/` 下 `npm test && npm run build` | **18 文件 / 53 passed**；`vue-tsc --noEmit && vite build` 退出码 0 | AC-3、AC-8 ~ AC-12 |
| 前端体积预算 | T14 基线 `153.67 kB` → 终版 `183.84 kB` | JS gzip 增量 **+30.17 kB**（≤ 60 kB）；CSS gzip `14.96 kB` | NFR-6、AC-12 |
| 静态质量门禁 | `backend/*.py`、`scripts/*.py`、`frontend/src/**/*.{ts,vue,css}`、`labs/cuda-memory/access.cu` | 函数 > 50 行数量 **0**；空 `except: pass` / 空 `catch` **0**；非令牌区十六进制色值 **0** | AC-4、AC-6、AC-9 |
| CUDA 编译校验 | WSL `nvcc -O3 -std=c++17 -arch=sm_120a -lineinfo labs/cuda-memory/access.cu` | 零错误零告警编译通过（`NVCC_BUILD_OK`） | AC-7 |
| 历史文档与报告保护 | `git diff --diff-filter=D --name-only 4512241..HEAD` | 未删除任何既有 `docs/*.md`、`PROGRESS.md` 或 `reports/*` | AC-7 |

---

## Phase 5：公网 HTTPS 上线与 ICP 备案合规展示（FR-8，2026-12-01）

- [x] **T25：新增 ICP 备案常量与 `IcpFooter.vue` 共享组件及单测**
  - **改动文件（3）**：`frontend/src/brand.ts`（修改，导出 `ICP_FILING_NUMBER` 与 `ICP_FILING_URL`）、`frontend/src/components/IcpFooter.vue`（新建）、`frontend/tests/IcpFooter.test.ts`（新建）
  - **TDD 闭环**：先编写失败单测断言 `IcpFooter` 渲染 `湘ICP备2026059213号`、链接 `https://beian.miit.gov.cn/`、`target="_blank"`、`rel="noopener noreferrer"` 及 `auth`/`sidebar` 变体类 → 实现 → `npm test && npm run build` 全绿。
  - **建议 Commit**：`feat(frontend): add ICP filing constants and IcpFooter component`

- [x] **T26：在登录页 `AuthGate.vue` 挂载 ICP 备案页脚与令牌样式**
  - **改动文件（3）**：`frontend/src/AuthGate.vue`（修改，挂载 `<IcpFooter variant="auth" />`）、`frontend/src/auth.css`（修改，调整 `.auth-page` 布局并增加 `.icp-footer--auth` 令牌样式）、`frontend/tests/IcpFooter.test.ts`（修改，追加 `AuthGate` 未登录页展示断言）
  - **TDD 闭环**：先追加 `AuthGate` 失败断言确认 Red → 实现 → `styleTokens.test.ts` 与 `npm test && npm run build` 全绿。
  - **建议 Commit**：`feat(frontend): display ICP filing notice on sign-in screen`

- [x] **T27：在侧边栏 `ChatSidebar.vue` 挂载 ICP 备案页脚与令牌样式**
  - **改动文件（3）**：`frontend/src/components/ChatSidebar.vue`（修改，在 `<UserMenu />` 下方挂载 `<IcpFooter variant="sidebar" />`）、`frontend/src/styles/layout.css`（修改，补充 `.icp-footer` 与 `.icp-footer--sidebar` 令牌样式）、`frontend/tests/IcpFooter.test.ts`（修改，追加 `ChatSidebar` 展示断言）
  - **TDD 闭环**：先追加 `ChatSidebar` 失败断言确认 Red → 实现 → `styleTokens.test.ts`（含视口锁定门禁）与 `npm test && npm run build` 全绿。
  - **建议 Commit**：`feat(frontend): display ICP filing notice in sidebar footer`

- [x] **T28：配置 `www` 永久重定向并增强公网验收脚本 `scripts/check-ecs-platform.py`**
  - **改动文件（3）**：`deploy/Caddyfile.https`（修改，新增 `www.{$SITE_DOMAIN}` → `https://{$SITE_DOMAIN}{uri} 308`）、`scripts/check-ecs-platform.py`（修改，支持 `--base-url`、`--www-host`、`--expect-icp`、`--output` 及安全 Cookie/跳转/备案校验，每函数 ≤ 50 行）、`backend/tests/test_scripts.py`（修改，追加离线单测与 `Caddyfile.https` 规则断言）
  - **TDD 闭环**：先在 `test_scripts.py` 编写失败测试确认 Red → 实现 → WSL `pytest backend/tests -q` 全绿（含 AST 与脚本门禁）。
  - **建议 Commit**：`feat(deploy): add www redirect and public HTTPS smoke checks`

- [x] **T29：ECS 在线备份、同步更新镜像切公网 HTTPS 与完整端到端验收归档**
  - **改动文件（3）**：`reports/ecs-public-https-launch.json`（新建，公网上线与运行时实测报告）、`docs/ecs-deployment.md`（修改，更新公网 HTTPS 运行说明与实测记录）、`PROGRESS.md`（修改，更新公网上线与镜像同步状态）
  - **验证闭环**：ECS 在线备份与 `--verify` 复验 → 本机打包新版源码（复用离线 wheelhouse，不带 `--data`）→ 上传重建镜像并以 `SITE_DOMAIN=wang-ailab.cn` 启用 `compose.yaml` + `compose.https.yaml` → 修复 WSL2+TUN PMTU 黑洞并启动本机 `llama.cpp` 与 `model` 隧道 → 实测公网 HTTPS、TLSv1.3、`www` 308 跳转、备案号展示、安全头、未登录 401 及 `127.0.0.1:18080` 48KB 大包推理往返 → 归档文档与报告。
  - **建议 Commit**：`docs(deploy): record wang-ailab.cn public HTTPS launch and verification`

---

## Phase 5 公网上线实测证据（2026-12-01）

| 验收维度 | 实测方式 | 实测结果 | 对应标准 |
| --- | --- | --- | --- |
| 前端全量单测与构建 | `npm --prefix frontend test` + `build` | **19 文件 / 62 passed**；`vue-tsc` + `vite build` 退出码 0（主 JS gzip `158.60 kB` + `highlight` `27.10 kB`，CSS `15.10 kB`） | AC-13 |
| 后端与脚本全量测试 | WSL `pytest backend/tests -q` | **64 passed**（含 `Caddyfile.https`、`check-ecs-platform.py` 与 `ssh_tcp_clamp.py` 单测及 AST 门禁） | AC-14 |
| ECS 升级前备份与容器 | `backup-platform.py --verify` & `docker compose ps` | 快照 `snapshot-20261201T120646Z-db91d890` 复验通过；升级后保留 `users:1, conversations:5, messages:38, images:1`（`0700/0600` UID `10001`），`platform` `healthy`，`SECURE_COOKIES=1` | AC-15 |
| 公网 HTTPS 与本地模型链路 | `https://wang-ailab.cn` / `www` 实测 & ECS `127.0.0.1:18080` | `http://` & `https://www.` 均 `308` 跳转；Let's Encrypt TLSv1.3 有效；含 `湘ICP备2026059213号` 与工信部链接；`/api/health` `200` + 安全头；`/api/conversations` 匿名 `401`；48,138 字节隧道推理往返通过 | AC-16（登录态交互脚本待管理员密码执行） |

---

## Phase 6：取消云端与本地输出上限及成员云端每日配额（FR-9，2026-12-02）

- [x] **T30：后端配置模型与输入校验取消硬上限及成员配额默认值**
  - **改动文件（3）**：`backend/settings.py`、`backend/providers.py`、`backend/routes.py`
  - **TDD 闭环**：更新/新增 `backend/tests/test_cloud.py` 与 `backend/tests/test_refactor_units.py` 用例覆盖 `None` 输出配置、`> 16384` 上限校验与 `PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS` 解析（Red → Green）。
  - **建议 Commit**：`feat(backend): allow unlimited output tokens and disable default cloud quota`

- [x] **T31：后端运行时与流式生成默认省略 `max_tokens` 并取消成员 2048 截断与默认配额**
  - **改动文件（3）**：`backend/runtime.py`、`backend/generation.py`、`deploy/compose.yaml`
  - **TDD 闭环**：更新/新增 `backend/tests/test_auth.py`、`backend/tests/test_chat.py`、`backend/tests/test_cloud.py`、`backend/tests/test_refactor_units.py` 断言默认请求体不含 `max_tokens`、显式 `max_tokens` 透传、成员无 2048 截断且默认不限每日次数、显式正整数配额仍生效 → WSL `pytest backend/tests -q` 全绿。
  - **建议 Commit**：`feat(backend): omit max_tokens when unlimited and remove member caps`

- [x] **T32：本地模型配置与 `serve-qwen.sh` 切换为 `--predict -1`**
  - **改动文件（3）**：`configs/qwen3.5-9b.json`、`scripts/serve-qwen.sh`、`backend/tests/test_scripts.py`
  - **TDD 闭环**：在 `test_scripts.py` 增加对 `configs/qwen3.5-9b.json` 与 `serve-qwen.sh` `--predict -1` 的测试（Red → Green）→ WSL `pytest backend/tests -q` 全绿。
  - **建议 Commit**：`feat(local): allow unlimited prediction length for local Qwen3.5-9B`

- [x] **T33：前端状态与 `ProviderSettings.vue` 支持“不限（模型默认）”与可选上限**
  - **改动文件（4→拆两微步，每步 ≤ 3 文件）**：
    - T33a：`frontend/src/api.ts`、`frontend/src/composables/useModelStatus.ts`、`frontend/src/composables/useChatSession.ts`（+ 测试 `useModelStatus.test.ts`）
    - T33b：`frontend/src/ProviderSettings.vue`、`frontend/tests/ProviderSettings.test.ts`（新建）
  - **TDD 闭环**：先写失败测试（默认 `null`、预算版本升级清旧缓存、`'unlimited'` 持久化、下拉默认“不限”、管理员留空保存 `null`、普通成员显示“不限”）→ 实现 → `npm test && npm run build` 全绿。
  - **建议 Commit**：`feat(frontend): default to unlimited output tokens with optional manual cap`

- [x] **T34：杭州 ECS 备份、离线重建升级、同步更新 `cloud-config.json` 与本地模型重启验收**
  - **验证闭环**：ECS 在线备份 + `--verify` → 白名单打包（不带 `--data`）→ 上传并离线重建 `platform` → 更新 `/var/lib/personal-qwen/cloud-config.json` 为 `null` → 重启本机 `Qwen3.5-9B`（`--predict -1`）并实测 `127.0.0.1:18080/health` 与 `https://wang-ailab.cn/api/health` → 更新 `docs/03-roadmap.md`。

## Phase 6 实测证据（2026-12-02）

| 验收维度 | 实测方式 | 实测结果 | 对应标准 |
| --- | --- | --- | --- |
| 后端与脚本全量测试 | WSL venv `pytest backend/tests -q` | **67 passed**（含无上限输出、成员配额取消、`--predict -1` 与 AST 质量门禁） | AC-17、AC-18 |
| 前端全量单测与构建 | `npm --prefix frontend test` + `build` | **20 文件 / 66 passed**；`vue-tsc` + `vite build` 退出码 0（`index-D5XklWQ7.js` gzip `158.90 kB` + `highlight` `27.10 kB`，CSS `15.10 kB`） | AC-19 |
| ECS 备份与离线部署 | `backup-platform.py --data /var/lib/personal-qwen` & `docker compose up -d --wait` | 快照 `snapshot-20261202T061001Z-5ca4476c` 复验通过（`users:2, conversations:12, messages:70, images:2`）；离线重建 `platform` `healthy`，`PERSONAL_QWEN_MEMBER_CLOUD_DAILY_REQUESTS=0` | AC-20 |
| 线上配置与公网/隧道实测 | `cloud-config.json`、`https://wang-ailab.cn`、ECS `127.0.0.1:18080` | `cloud-config.json` `default_output_tokens: null, max_output_tokens: null`；`https://wang-ailab.cn/api/health` `200` 且已提供 `index-D5XklWQ7.js`；本地 `Qwen3.5-9B` 已以 `--predict -1` 重启，隧道 `/health` `{"status":"ok"}`、`/props` `n_ctx: 32768, vision: true` | AC-20 |

---

## Phase 7：开放新用户自助注册与初始 10 名额管控（FR-10，2026-12-04）

- [x] **T35：后端持久化注册配置、旧库迁移、原子名额控制与注册限速（`backend/auth_store.py`）**
  - **改动文件（2）**：`backend/auth_store.py`、`backend/tests/test_registration.py`（新建）
  - **TDD 闭环**：先在 `test_registration.py` 编写失败单测覆盖：旧版 `auth.sqlite3` 幂等迁移（存量账号 `source='admin'` 不占名额）、默认 `enabled=True, quota=10`、未初始化管理员 fail-closed（`403`）、正常自助注册（`role='member'`、`must_change_password=False`、`source='self'`）、禁用已注册账号不返还名额、重复用户名 `409`/非法输入 `422` 不扣名额、并发超额注册严格零超发、单 IP 15 分钟 5 次尝试 / 2 次成功限速（`429`）、`update_registration` 开关与上限校验（Red）→ 实现 `AuthStore` 变更且单函数 ≤ 50 行（Green）→ WSL `pytest backend/tests -q` 全绿。
  - **建议 Commit**：`feat(auth): add atomic self-registration quota and rate limits`

- [x] **T36：后端公开注册接口、可信回环反代 IP 解析、中间件放行与管理员注册管控接口**
  - **改动文件（3）**：`backend/auth.py`、`backend/auth_middleware.py`、`backend/tests/test_auth.py`
  - **TDD 闭环**：在 `test_auth.py` 更新未初始化管理员前 `/api/auth/me` 与 `/api/auth/register` 断言，并新增端到端 API 单测覆盖 `POST /api/auth/register`（`201` + 直发 Cookie + 个人隔离 + 跨站 CSRF 403 / 非 JSON 415 拦截）、`_client_ip` 回环反代取最右侧 `X-Forwarded-For` 与非回环忽略该头、`GET/PUT /api/admin/registration` 管理员管控与普通成员 `403`（Red）→ 实现路由与中间件变更且单函数 ≤ 50 行（Green）→ WSL `pytest backend/tests -q` 全绿（含 AST 质量门禁）。
  - **建议 Commit**：`feat(auth): expose public register endpoint and admin registration controls`

- [x] **T37a：前端认证类型与 `AuthGate.vue` 登录/自助注册切换**
  - **改动文件（3）**：`frontend/src/api.ts`、`frontend/src/AuthGate.vue`、`frontend/tests/AuthGate.test.ts`（新建）
  - **TDD 闭环**：在 `AuthGate.test.ts` 编写失败单测覆盖：`registration_open: true` 时显示“登录 / 注册”切换、两次密码不一致前端拦截、注册成功直接进入学习空间且页面不展示剩余名额数字、`registration_open: false` 时隐藏注册入口、提交遇 `403` 后提示错误并回刷状态（Red）→ 更新 `api.ts` 与 `AuthGate.vue`（兼容既有 `IcpFooter.test.ts`）（Green）→ `npm --prefix frontend test` 与 `npm --prefix frontend run build` 全绿。
  - **建议 Commit**：`feat(frontend): add self-registration flow to AuthGate`

- [x] **T37b：登录/注册分段切换与账号管理名额面板设计令牌样式**
  - **改动文件（2）**：`frontend/src/auth.css`、`frontend/src/styles/overlays.css`
  - **TDD 闭环**：编写多行标准 CSS（全量使用 `tokens.css` 变量、零硬编码十六进制色值），运行 `npm --prefix frontend test`（含 `styleTokens.test.ts`）与 `npm --prefix frontend run build` 验证零回归。
  - **建议 Commit**：`style(frontend): add tokenized styles for registration tabs and quota panel`

- [x] **T38：`AccountManager.vue` 管理员自助注册管控面板与账号来源标注**
  - **改动文件（2）**：`frontend/src/AccountManager.vue`、`frontend/tests/AccountManager.test.ts`（新建）
  - **TDD 闭环**：在 `AccountManager.test.ts` 编写失败单测覆盖：加载并展示已用/上限/剩余名额与开放状态、切换开关与调整上限提交 `PUT /api/admin/registration` 并回显最新状态、账号列表清晰区分管理员/自助注册/管理员创建（Red）→ 实现 `AccountManager.vue`（Green）→ `npm --prefix frontend test` 与 `npm --prefix frontend run build` 全绿。
  - **建议 Commit**：`feat(frontend): add admin registration quota controls in AccountManager`

- [x] **T39：更新项目文档并执行本地全仓回归终验**
  - **改动文件（2）**：`docs/accounts.md`、`PROGRESS.md`
  - **验证闭环**：同步更新公开注册机制、10 名额口径、反代 IP 限速与管理员管控说明；执行全量 WSL `pytest backend/tests -q`、`npm --prefix frontend test`、`npm --prefix frontend run build`，确认零回归、零新增第三方依赖、JS gzip 体积预算与 AST 门禁全部通过。
  - **建议 Commit**：`docs(auth): document self-registration quota and admin controls`

- [x] **T40：杭州 ECS 备份、离线重建升级与公网实测验收**
  - **改动文件（2）**：`reports/ecs-registration-launch.json`（新建）、`docs/03-roadmap.md`
  - **验证闭环**：ECS 执行在线备份 `backup-platform.py` + `--verify` → 本机执行 `scripts/package-ecs.py` 白名单打包（不带 `--data`）→ 上传并离线重建 `platform` 容器（确认 `/var/lib/personal-qwen` 存量数据零丢失、存量账号自动标记 `source='admin'` 不占名额）→ 实测 `platform` `healthy`、`https://wang-ailab.cn/api/health` `200`、`https://wang-ailab.cn/api/auth/me` 返回 `registration_open: true` 且不泄露名额数字、新版前端在线生效 → 落盘验收证据并补充 Phase 7 实测表格。
  - **建议 Commit**：`chore(deploy): record ECS launch verification for self-registration`

## Phase 7 实测证据（2026-12-04）

| 验收维度 | 实测方式 | 实测结果 | 对应标准 |
| --- | --- | --- | --- |
| 后端与脚本全量测试 | WSL venv `pytest backend/tests -q` | **77 passed**（含旧库迁移、并发零超发、禁用不返还、反代右侧 `X-Forwarded-For` IP 限速、CSRF、管理员接口及 AST 质量门禁） | AC-21、AC-23 |
| 前端全量单测与构建 | `npm --prefix frontend test` + `build` | **22 文件 / 71 passed**；`vue-tsc` + `vite build` 退出码 0（`index-BBdEO6VG.js` gzip `159.98 kB` + `highlight` `27.10 kB`，CSS `15.34 kB`）；零新增第三方依赖 | AC-22、AC-23 |
| ECS 升级前备份与迁移 | `backup-platform.py` & ECS SQLite 只读核验 | 快照 `snapshot-20261203T165441Z-9a835b9e` 隔离复验通过；离线重建后 `platform` `healthy`，保留 `users: 2, conversations: 14, messages: 76, images: 2`（权限 `0o700/0o600` UID `10001`），`registration_settings: {enabled: true, quota: 10}`，存量 2 账号均为 `source='admin'`（自助注册已用 `0/10`） | AC-24 |
| 公网 HTTPS 实时验收 | `https://wang-ailab.cn` 实测 | `/api/health` `200 ok`；`/api/auth/me` `200` 且返回 `{"user":null,"setup_required":false,"registration_open":true}`（无名额字段泄露）；匿名 `/api/admin/registration` `401`；跨站 `POST /api/auth/register` `403`；首页加载 `index-BBdEO6VG.js` 与 `index-CbnApT92.css`；证据见 `reports/ecs-registration-launch.json` | AC-24 |

