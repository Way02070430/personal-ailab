# Personal Qwen

面向自己和少量同学的技术学习平台。先跑通功能，再测量瓶颈，最后优化。

当前已完成 Qwen3.5-9B 本地 CUDA 推理和第一版聊天闭环：Vue 3 + TypeScript + Vite、FastAPI、SQLite、llama.cpp。支持文字/图片输入、流式回答、停止、历史恢复、会话管理和 LaTeX 公式渲染。当前上下文 32K，默认单次输出预算 12,288 tokens，最高 16,384。

已加入通用 Chat Completions 云端接入，并配置 DeepSeek Flash。本地／云端分别保存会话和输出预算，云端默认 2,048 tokens，关闭思考模式；密钥仅保存在后端。使用方式与边界见 [云端模型说明](docs/cloud-models.md)。

本机入口：<http://127.0.0.1:8010>（服务需按需手动启动，不默认常驻）。项目总体进度与交接见 [项目进度](PROGRESS.md)，新环境迁移与源码外资产清单见 [迁移清单](docs/migration-checklist.md)；启动、构建、数据位置与限制见 [平台说明](docs/platform.md)，模型文件和参数见 [模型部署](docs/qwen3.5-9b.md)，引擎编译见 [本地推理引擎](docs/local-runtime.md)。

```text
浏览器 Vue → FastAPI :8010 → llama.cpp :8080 → RTX 5060 Ti
                  ↕
             SQLite / 图片
```

## 工程规范与当前重构进度（SDD + TDD）

项目已接入项目级 SDD + TDD 工程规范与代码质量约束：

- **项目规则**：[GEMINI.md](GEMINI.md)、[SDD+TDD 工作流](.agents/rules/sdd-tdd-workflow.md)、[代码质量约束](.agents/rules/code-quality.md)
- **SDD 规格文档**：[01 需求规格](docs/01-requirements.md)、[02 架构设计](docs/02-architecture.md)、[03 交付路线](docs/03-roadmap.md)

当前全仓整理进度（共 50 项原子任务：已完成 6 项，待做 44 项）：

1. **已完成 — Phase 1 后端重构（T01–T06）**：`backend/` 已在保持既有 HTTP API、SQLite 表结构与 `Dockerfile` 扁平拷贝兼容的前提下拆分为 `app.py`、`routes.py`、`generation.py`、`runtime.py`、`media.py`、`auth.py`、`auth_store.py`、`auth_middleware.py`、`store.py`、`providers.py`、`settings.py`；消除本地探测静默吞异常，全后端满足单函数 ≤ 50 行与零空 `except: pass` 自动化门禁（WSL venv `pytest backend/tests -q` 最新复验 51 项通过）。
2. **待执行 — Phase 2 前端结构重构（T07–T14）**：尚未改动前端源码；计划引入 Vitest 测试体系、强类型 `api.ts`、拆分 `App.vue` 与无损格式化 `style.css` / `auth.css`。
3. **待审批/待执行 — Phase 2B 前端视觉美化与体验增强（T14a–T14z）**：已完成 FR-7 需求与架构设计（AI Lab 品牌更名、设计令牌、深色模式、移动端适配、代码高亮与一键复制、粘贴/拖拽图片、统一弹窗与快捷键），路线图待最终确认并在 Phase 2 完成后依次执行。
4. **待执行 — Phase 3 运维脚本整理（T15–T22）与 Phase 4 CUDA 实验整理及终验（T23–T24）**：抽取共享进程停止辅助、拆分超长脚本与 `labs/cuda-memory/access.cu` 主函数，并完成全仓门禁复验。

## 后续阶段

1. 当前优先：账号、会话隔离、基础配额、Docker Compose、Caddy、在线快照备份校验与本地推理隧道已在 99 元 ECS 验证。域名 `wang-ailab.cn` 已通过实名认证并提交 ICP 备案，等待备案审核通过后完成 DNS 解析、HTTPS 启用与备案号展示验收。进度见 [ECS 部署说明](docs/ecs-deployment.md)。
2. 暂缓：资料上传、解析与检索问答；之后保存来源、展示引用，建立技术资料与代码学习的评测集。
3. 已开始：固定长度的本地推理基线与前缀缓存实验，分别记录输入处理、生成和首段文字耗时；连续追问、会话切换、双用户负载、回答质量和正式长输出基准仍待补齐。
4. 已开始：沿 llama.cpp / GGML 实际调用链学习 C++、CUDA，已完成合并访存小实验及全量正确性校验，详见 [性能与学习记录](docs/performance-learning.md)。引擎 kernel 优化需先排查 WSL profiling 工具链并取得有效算子耗时数据。

云端平台已通过 SSH 私有入口 <http://127.0.0.1:8012> 验证，需先启动本机隧道；公网网站尚未开放。原有 4 段对话、26 条消息和图片已完成初始迁移，之后本地与云端数据分别保存，不自动同步。账号说明见 [登录与权限](docs/accounts.md)。验收证据见 `reports/ecs-platform-smoke.json`、`reports/ecs-host-runtime.json`、`reports/ecs-backup-verification.json` 和 `backend/tests/`。
