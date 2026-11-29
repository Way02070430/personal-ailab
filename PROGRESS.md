# Personal Qwen 项目进度与交接

更新：2026-11-29（Asia/Hong_Kong）。依据当前源码、锁文件、验收报告及本次复验；历史测试结果不代表服务此刻正在运行。本文不包含密码、API Key 或 SSH 私钥内容。

## 1. 项目目标与当前技术栈

面向本人和少量同学的技术问答、代码学习平台；按“先实现功能，再测瓶颈，最后优化”推进，同时学习 Linux、C++、CUDA 和推理原理。个人资料库/RAG 已主动暂缓。

```text
本地：浏览器 → Vue 静态资源 / FastAPI :8010 → llama.cpp :8080 → 本地 GPU
云端私有入口：本机 :8012 → SSH → ECS Caddy :18010 → FastAPI :18011
                                                   ├─ SQLite / 图片
                                                   ├─ 云端 Chat Completions API
                                                   └─ :18080 → SSH → 本机 llama.cpp :8080
```

| 目录/文件 | 实际用途 |
| --- | --- |
| `backend/app.py`、`auth.py`、`store.py`、`providers.py`、`settings.py` | FastAPI、流式聊天、账号隔离、SQLite、兼容云端连接、环境配置 |
| `frontend/src/`、`frontend/package-lock.json` | Vue 3 + TypeScript + Vite；Markdown/KaTeX 渲染，账号及模型设置界面 |
| `configs/qwen3.5-9b.json`、`llama-cpp.lock.json` | 模型版本、SHA256、推理参数、引擎 commit 和 CUDA 架构 |
| `models/qwen3.5-9b/`、`third_party/llama.cpp/` | GGUF 权重/视觉投影器；独立的上游 C++/CUDA 源码仓库 |
| `Dockerfile`、`deploy/` | ECS 应用镜像、Compose、Caddy 私有 HTTP 和待启用 HTTPS 配置 |
| `scripts/` | 编译、下载校验、启动/停止、隧道、账号/密钥维护、备份、验收和基准 |
| `labs/cuda-memory/` | 独立 CUDA 合并访存实验；尚未接入推理引擎 |
| `reports/`、`docs/`、`logs/` | 带日期的验收/性能证据、运行说明、运行日志 |

**Git 实况：**根目录 `D:\code\personal-qwen` 已初始化项目级 Git 仓库（`main` 分支），完成 `.gitignore` / `.gitattributes` 审查与清理（移除误留的 `docs/debug.log`），尚未配置或推送到远程 GitHub 仓库。`third_party/llama.cpp` 仍为被 `.gitignore` 排除的独立上游 Git 仓库，HEAD 为 `2a8bf0f593472159d8805e9c2a6efb482634db05`、detached HEAD，状态干净且与锁文件一致。

## 2. 已完成并验证的功能

### 模型与应用

- 本地 Qwen3.5-9B：`models/qwen3.5-9b/Qwen3.5-9B-Q4_K_M.gguf`，Q4_K_M，5,680,522,464 字节；视觉投影器 `mmproj-F16.gguf`，918,166,080 字节。本次确认文件存在且大小与配置一致；下载脚本负责 SHA256 校验。
- llama.cpp CUDA Release，架构 `120a`；模型全部层卸载 GPU，单 slot，上下文 32,768，关闭思考。监听 `127.0.0.1:8080`，OpenAI 兼容接口 `/v1/chat/completions`，模型 ID `qwen3.5-9b`；原生 `/completion` 用于性能实验。
- 文字/单图问答、SSE 流式输出、停止生成、会话搜索/重命名/删除、历史恢复、复制、Markdown 导出、Markdown/LaTeX 公式显示已跑通。视觉能力读取运行时 `/props`，不是只依赖模型自述。
- 本地默认输出预算 12,288、最大 16,384 tokens；历史端到端测试实际生成并保存 12,288 tokens，见 `reports/platform-long-output.json`。预算不是保证输出长度，输入和输出仍共用 32K 上下文。
- SQLite 分为 `app.sqlite3`（会话）与 `auth.sqlite3`（账号/会话凭证）。管理员邀请成员、首次改密、登录限速、账号禁用、个人会话/图片隔离、管理员配置权限均有测试；没有公开注册。单用户同时一个生成任务，平台默认全局最多两个活动请求，引擎仍是一个 slot。
- 通用 Bearer + Chat Completions + SSE 云端接入和本地/云端切换已实现。目前已验证的实际连接为 `https://api.deepseek.com` / `deepseek-flash`，云端默认输出 2,048、关闭思考；普通成员云端上限 2,048、每天 10 次（UTC，失败/停止亦计次），管理员不受成员日次数限制。这是次数限制，不是金额预算。
- DeepSeek 历史短请求真实返回 `OK`（168 输入、1 输出 token），见 `reports/deepseek-connection.json`；通用兼容性主要以模拟上游验证，不能视为所有服务商均已实测。

### 业务接口

除健康及登录相关入口外，需要账号 Cookie；管理接口限管理员。

| 接口 | 用途 |
| --- | --- |
| `GET /api/health`、`GET /api/status` | 应用健康、模型运行能力 |
| `/api/auth/me`、`login`、`logout`、`password` | 身份、登录、退出、改密，方法见 `backend/auth.py` |
| `GET/POST /api/conversations` | 列表、创建会话 |
| `GET/PATCH/DELETE /api/conversations/{id}` | 查询、重命名、删除 |
| `POST /api/conversations/{id}/messages`、`/stop` | SSE 生成、停止 |
| `GET /api/images/{name}` | 有归属检查的图片访问 |
| `GET/PUT /api/cloud`、`POST /api/cloud/test` | 云端配置、读取模型列表验证连接（测试连接不生成聊天） |
| `GET/POST /api/admin/users`、`PATCH /api/admin/users/{uid}` | 成员管理 |

### 云端部署、备份与实验

- 杭州 ECS：2 vCPU / 2 GiB、3 Mbps、40 GiB，Ubuntu 24.04；已部署 Docker Engine 29.10.1、Compose 5.8.0、Caddy 2.11.9。**2026-11-29 本次远程复验：Compose 配置有效，Caddy running、platform healthy，Caddy 回环入口健康返回 OK。**
- ECS 源码 `/opt/personal-qwen/app`，持久数据 `/var/lib/personal-qwen`。平台 UID 10001、只读根文件系统、单 worker，平台/Caddy 内存限制分别为 768/128 MiB；应用端口均绑定回环。两条受限 SSH 隧道的端口限制及禁止 shell 已验收，见 `reports/ecs-link-restrictions.json`。
- 原有数据已迁移到 ECS，之后本地与 ECS 的账号、历史、配置各自独立，不自动同步。云端真实文字、图片、停止及持久化历史验收通过，见 `reports/ecs-platform-smoke.json`。
- 在线备份脚本 `scripts/backup-platform.py` 已上传 ECS `/opt/personal-qwen/setup/`，通过文件哈希、SQLite 完整性、归属/附件检查和隔离恢复；2026-11-28 快照含 1 个账号、4 段会话、36 条消息、1 张图片。副本移除登录会话，不影响生产登录；证据 `reports/ecs-backup-verification.json`。这不是异机灾备。
- 基线脚本 `scripts/benchmark-inference.py`：固定输入 256/2048/8192 tokens、输出 128、单并发、预热、各三轮；历史中位生成速度约 58～61 tokens/s，首段文字约 118/646/2477 ms。重复相同 2K 前缀时约 634 → 49 ms，属于已有缓存命中效果。见 `reports/inference-baseline.json`、`prefix-cache-experiment.json`。
- CUDA 实验 `labs/cuda-memory/access.cu`、`scripts/run-cuda-memory.sh` 已编译运行并验证所有输出；相邻/跨步访问有效带宽约 370.7/12.9 GB/s。这是独立实验，不是模型加速成果。
- **2026-11-29 本次复验：后端 `pytest` 33 项通过；前端 `npm test` 5 项通过；`npm run build` 类型检查与生产构建通过。**本次未重新执行模型生成、付费 API、长输出或 CUDA 压测。

## 3. 环境与启动方式

### 当前环境与迁移边界

- Windows 项目 `D:\code\personal-qwen`，WSL2 发行版 `Ubuntu-24.04`，Linux 对应 `/mnt/d/code/personal-qwen`；当前 Linux 用户 `pc`。
- 硬件：RTX 5060 Ti 16 GiB、i5-13400F、32 GiB RAM。当前检测：驱动 621.01、Python 3.12.3、G++ 13.3、CUDA Toolkit 12.8、CMake 3.28.3、Ninja 1.11.1；Windows Node 22.23.4 / npm 10.9.9。前端要求 Node 22.12+。
- Python venv `$HOME/.venvs/personal-qwen/`；引擎二进制 `$HOME/.cache/personal-qwen/llama.cpp/<锁定commit>/cuda-release/bin/llama`。本次确认 venv、引擎二进制、模型和前端产物存在。编译依赖还包括 Git、curl、OpenSSL 开发库；需要可工作的 NVIDIA/WSL CUDA 环境。
- 本地私有数据 `$HOME/.local/share/personal-qwen/platform/`，含两套 SQLite、`images/`、`cloud-config.json`、`cloud-credential.json`。密码/密钥不在源码中，管理员名为 `admin`；新环境若无数据需要单独初始化账号。
- 隧道另依赖 `$HOME/.config/personal-qwen/ecs.json`、`$HOME/.ssh/personal-qwen/ecs-model_ed25519`、`ecs-view_ed25519`、`ecs_known_hosts`；这些不随源码迁移，须安全传输/重新配置并保持私钥 0600、目录 0700。Workbench 凭据也是环境外资产。
- `.gitignore` 排除模型、第三方源码、缓存、日志、node_modules 和前端 dist；复制源码不等于带走模型、编译产物、数据和凭据。不要把私有文件放进版本库。

### 依赖准备与首次初始化（WSL/Linux）

以下路径在另一环境应按实际位置修改。启动脚本会从脚本路径计算项目目录，但使用当前 `$HOME` 下固定的 venv/cache。

```bash
cd /mnt/d/code/personal-qwen
python3 -m venv "$HOME/.venvs/personal-qwen"
"$HOME/.venvs/personal-qwen/bin/python" -m pip install -r backend/requirements.lock.txt

# 仅在缺失引擎/模型，或迁移后需要重建校验时执行：
bash scripts/build-llama.sh
"$HOME/.venvs/personal-qwen/bin/python" scripts/download-qwen.py

# 仅对没有管理员的新数据目录执行；交互式隐藏输入，不覆盖现有管理员：
"$HOME/.venvs/personal-qwen/bin/python" scripts/manage-accounts.py
```

前端已在 Windows 验证构建，PowerShell：

```powershell
cd D:\code\personal-qwen\frontend
npm ci
npm run build
```

使用纯 Linux 开发环境时，在已安装符合版本的 Node/npm 后，同样进入 `frontend/` 执行 `npm ci`、`npm run build`；该新环境需自行复验。生产前端由 FastAPI 提供，无需另开 Vite；`npm run dev` 的 `/api` 代理到 8010。

### 拉起当前本地服务

**本次检查时本机 8080、8010、8012 均连接被拒绝；没有把历史“已跑通”写成当前在线。**需要恢复时，在项目目录的 PowerShell 执行：

```powershell
cd D:\code\personal-qwen
powershell -ExecutionPolicy Bypass -File .\scripts\start-qwen.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\start-platform.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\start-ecs-links.ps1
```

等待模型加载后检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8080/health
Invoke-RestMethod http://127.0.0.1:8010/api/health
Invoke-RestMethod http://127.0.0.1:8012/api/health
```

已有服务运行时跳过相应启动脚本；模型/平台脚本会因端口占用退出。访问本地应用用 `http://127.0.0.1:8010/`，云端私有应用用 `http://127.0.0.1:8012/`，它们的数据不自动同步。仅用云端实例时，无需启动本地 8010 平台，但本地模型及隧道仍需运行。

直接从 WSL/Linux 启动时，在不同终端分别执行（均在项目根目录；前台运行）：

```bash
bash scripts/serve-qwen.sh
# 另一个终端：
bash scripts/serve-platform.sh
# 需要云端私有访问时，再分别开两个终端：
bash scripts/serve-ecs-link.sh model
bash scripts/serve-ecs-link.sh view
```

本机重启/WSL 关闭后需要手动恢复；未配置本机开机自启。停止本机进程：

```bash
python3 scripts/stop-ecs-links.py
python3 scripts/stop-platform.py
python3 scripts/stop-qwen.py
```

ECS 上现有镜像和持久数据的启动命令为 `docker compose -f /opt/personal-qwen/app/deploy/compose.yaml up -d`。从零重建镜像还需要已构建 `frontend/dist` 和 `.cache/ecs-transfer/wheelhouse/` 中的 18 个锁定运行时 wheel；Dockerfile 是离线 pip 构建，不能只复制 Dockerfile 就复现。镜像固定为 Docker 官方发布者的 ECR Public 摘要，详见 `deploy/compose.yaml`、`reports/ecs-runtime-wheels.json`；历史直连 Docker Hub 不通。

复验命令（Linux venv / 前端目录分别执行）：

```bash
"$HOME/.venvs/personal-qwen/bin/python" -m pytest backend/tests -q
cd frontend
npm test
npm run build
```

## 4. 未完成项与已知问题

- **公网未开放：**域名 `wang-ailab.cn` 已实名认证，用户已提交 ICP 备案；截至本次没有审核通过/备案号的新证据。`deploy/compose.https.yaml`、`Caddyfile.https` 已准备并做过配置校验，但没有实际公网证书、HTTPS 和备案号展示验收。私有入口 8012 仍依赖本机查看隧道。
- **Profiler 阻塞：**Nsight Compute 2025.1.1 报 `LibraryNotLoaded`；Nsight Systems 2024.6.2 产物没有 CUDA kernel 数据，见 `reports/profiling-status.json`。没有有效引擎 kernel 占比/DRAM 吞吐证据，不能断言显存带宽已是瓶颈；尚未做生产内核修改或证明模型加速。
- **迁移不可只带源码：**模型、venv、引擎二进制、SQLite、密钥、隧道配置和离线 wheelhouse 分散在源码外/忽略目录，须按 `docs/migration-checklist.md` 独立迁移或重建；当前尚未在全新机器上完整演练迁移。本地与 ECS 的账号、对话、配置不自动同步，不能用旧初始迁移包覆盖当前云端数据。
- **备份仍有限：**仅手工同机快照/隔离恢复，尚无定时任务、保留策略、异机副本或正式生产整库回滚验收；在线双库与附件不是跨文件原子快照，附件并发删除会使备份失败，需要重试。已领取云备份的免费范围/超额规则仍待核对。
- **产品与评测边界：**无 RAG、文档上传检索、自动搜索、工具调用、多服务自动路由；只支持一个可配置云端连接。上下文溢出要求新建会话，未自动裁剪/摘要；没有公开注册、邮件找回或专用管理员恢复界面。真实多用户负载、长历史/图片性能、质量评测与费用预算未完成。
- **测试依赖提示：**本次 33 项后端测试通过，但有 Starlette 对 httpx TestClient 的弃用警告；暂未升级/迁移该依赖。不能把测试通过等同于新机器端到端推理已验证。
- **历史报告口径说明：**`README.md`、`docs/qwen3.5-9b.md` 与 `docs/ecs-deployment.md` 已同步为当前状态（并移除文档中的裸公网 IP）；早期带日期报告（如 2026-11-27 记录的 30 项后端测试）保留为历史证据，当前真实状态以本文、代码和最新复验为准。

## 5. 下一步具体任务（按优先级）

1. **P0（本机基线已完成，待新环境复验）：建立可迁移的开发基线。**已完成 `.gitignore` / `.gitattributes` 审查、移除杂散日志、同步更新 `README.md` / `docs/qwen3.5-9b.md` / `docs/ecs-deployment.md`、整理独立迁移清单 `docs/migration-checklist.md`，并初始化项目级 Git 仓库形成首次提交（未推送远程）。后续如需迁移到新机器，按 `docs/migration-checklist.md` 与本文第 3 节执行复验。
2. **P1：完成公网接入（依赖备案通过）。**确认备案结果后，处理 DNS/安全组，启用 `deploy/compose.https.yaml` 与 `Caddyfile.https`，设置 `SITE_DOMAIN` 和安全 Cookie；在前端增加备案号展示，再用 `scripts/check-ecs-platform.py` 验证登录、图片、流式停止及持久化。当前不要把配置文件存在写成 HTTPS 已上线。
3. **P1：取得有效 profiling 数据。**围绕 `reports/profiling-status.json`、`labs/cuda-memory/` 排查 WSL/驱动/分析工具兼容性；先用小实验验证 CUDA trace/counter 可用，再在维护窗口测引擎。拿到算子耗时后，再读/改 `ggml-cuda.cu`、`mmvq.cu` 或 `mmq.cu` 对应路径，并保留基准与正确性对照。
4. **P2：补真实使用场景评测。**扩展 `scripts/benchmark-inference.py` 或新增场景脚本，覆盖连续追问、会话切换、缓存失效、长输出和两个用户；分别记录排队、首段文字、生成速度、显存、成功率及质量。保留当前报告作基线，不把独立 CUDA 实验或缓存命中倍率当成整体收益。
5. **P2：完善可恢复运维。**基于 `scripts/backup-platform.py`、`docs/ecs-deployment.md` 增加定时/保留策略和经核对成本的异机备份，演练完整恢复；检查云备份权益范围。另安排锁定测试依赖的弃用告警处理，升级后复验认证、SSE 和取消行为。
