# 环境迁移与源码外资产清单

本文列出 **Personal Qwen** 从当前机器迁移到新机器（或重装 WSL / 迁移目录）时需要区分的所有资产。**复制或克隆 Git 源码仓库不等于带走模型、引擎编译产物、业务数据、凭据或 ECS 离线 wheel。**

> 切勿将任何密码、API Key、SSH 私钥、SQLite 数据库、旧迁移压缩包或凭据 JSON 提交到 Git 仓库。

## 1. 随 Git 源码仓库迁移的内容

- 应用代码：`backend/`、`frontend/src/`、`frontend/tests/`、`frontend/package*.json`、`frontend/index.html`、`frontend/tsconfig.json`、`frontend/vite.config.ts`
- 锁定配置：`configs/llama-cpp.lock.json`、`configs/qwen3.5-9b.json`、`backend/requirements*.txt`
- 部署配置与脚本：`Dockerfile`、`.dockerignore`、`deploy/`、`scripts/`
- 实验代码与文档：`labs/cuda-memory/`、`docs/`、`reports/`、`README.md`、`PROGRESS.md`

## 2. 源码外 / `.gitignore` 排除资产清单

### A. 可按脚本或锁文件重建的资产（无需跨机拷贝，可按需缓存迁移）

| 类别 | 当前路径 | 大小/特征 | 新环境重建或迁移方式 |
| --- | --- | --- | --- |
| 模型权重与视觉投影器 | `models/qwen3.5-9b/Qwen3.5-9B-Q4_K_M.gguf`<br>`models/qwen3.5-9b/mmproj-F16.gguf` | 5,680,522,464 B<br>918,166,080 B | 离线拷贝后，或在 WSL 执行 `download-qwen.py` 下载并按 `configs/qwen3.5-9b.json` 校验 SHA256 |
| llama.cpp 上游源码 | `third_party/llama.cpp/` | 独立 Git 仓库，锁定 commit `2a8bf0f593472159d8805e9c2a6efb482634db05` | 执行 `bash scripts/build-llama.sh` 自动拉取/检出并编译（或手动克隆并检出锁定 commit） |
| llama.cpp 编译产物 | `$HOME/.cache/personal-qwen/llama.cpp/<commit>/cuda-release/bin/llama` | CUDA Release（当前 `sm_120a`） | 新环境若 GPU 架构变化，先核对 `configs/llama-cpp.lock.json` 的 `cuda_architectures` 再运行 `scripts/build-llama.sh` |
| Python 虚拟环境 | `$HOME/.venvs/personal-qwen/` | Python 3.12 + 锁定依赖 | `python3 -m venv "$HOME/.venvs/personal-qwen"` 并安装 `backend/requirements.lock.txt` |
| 前端依赖与构建产物 | `frontend/node_modules/`、`frontend/dist/` | Node 22.12+ | 在 `frontend/` 执行 `npm ci` 和 `npm run build` |
| ECS 离线构建 wheelhouse | `.cache/ecs-transfer/wheelhouse/`（18 个锁定 `.whl`） | `Dockerfile` 离线 `pip --no-index` 构建必需 | 按 `reports/ecs-runtime-wheels.json` 与 `backend/requirements-runtime.lock.txt` 重新下载对应平台 wheel，或安全拷贝既有 `.whl` 目录 |
| 运行与编译日志 | `logs/` | 本地过程日志 | 无需迁移，运行后自动重新生成 |

### B. 不可自动重建的私有状态与凭据（必须通过安全离线通道迁移或重新签发）

| 类别 | 当前路径 | 权限要求 | 说明与注意事项 |
| --- | --- | --- | --- |
| 本地平台数据库与附件 | `$HOME/.local/share/personal-qwen/platform/app.sqlite3`<br>`$HOME/.local/share/personal-qwen/platform/auth.sqlite3`<br>`$HOME/.local/share/personal-qwen/platform/images/` | 目录 `0700`<br>文件 `0600` | **必须使用在线备份**（如 `scripts/backup-platform.py` 或 SQLite backup API），不要直接拷贝运行中的数据库主文件；若新环境无需旧历史，改用 `scripts/manage-accounts.py` 初始化新管理员 |
| 本地云端模型配置与密钥 | `$HOME/.local/share/personal-qwen/platform/cloud-config.json`<br>`$HOME/.local/share/personal-qwen/platform/cloud-credential.json` | `0600` | 可跳过迁移，在新环境通过界面保存配置后运行 `scripts/configure-cloud-key.py` 重新写入密钥 |
| ECS 隧道主机配置 | `$HOME/.config/personal-qwen/ecs.json` | 目录 `0700`<br>文件 `0600` | 仅含 `{"host": "<ECS 主机/IP>"}`，供 `scripts/serve-ecs-link.sh` 读取 |
| ECS 隧道 SSH 私钥与主机指纹 | `$HOME/.ssh/personal-qwen/ecs-model_ed25519`<br>`$HOME/.ssh/personal-qwen/ecs-view_ed25519`<br>`$HOME/.ssh/personal-qwen/ecs_known_hosts` | 目录 `0700`<br>私钥 `0600` | 严格保持权限；也可在新机器重新生成密钥对并在 ECS 更新 `qwen-tunnel` / `qwen-view` 的 `authorized_keys` |
| 阿里云 Workbench CLI 凭据 | Windows 本机 Workbench 配置目录 | 系统用户私有 | 属环境外工具凭据，在新机器重新登录配置，切勿复制到项目目录 |
| ECS 生产持久数据 | ECS `/var/lib/personal-qwen/` | UID `10001`<br>目录 `0700`、文件 `0600` | **与本地数据完全独立、不自动同步**；日常仅在 ECS 上通过 `backup-platform.py` 备份，严禁使用旧的 `initial-data.tar.gz` 或 `deploy-initial-ecs.sh` 覆盖线上数据 |

## 3. 新环境系统前置依赖

- **OS / GPU**：Windows + WSL2 Ubuntu 24.04（或纯 Linux），可工作的 NVIDIA CUDA 驱动与 CUDA Toolkit 12.8+
- **编译与运行时工具**：Python 3.12+、Git、curl、CMake 3.28+、Ninja、GCC/G++ 13+、OpenSSL 开发库（`libssl-dev`）
- **前端构建**：Node.js 22.12+ 与 npm（Windows 或 Linux 均可执行 `npm ci && npm run build`）

## 4. 新环境复验步骤（对应 `PROGRESS.md` 第 3 节）

完成源码克隆与资产准备后，按以下顺序验证：

1. **后端依赖与单元测试（WSL/Linux）**：
   ```bash
   python3 -m venv "$HOME/.venvs/personal-qwen"
   "$HOME/.venvs/personal-qwen/bin/python" -m pip install -r backend/requirements.lock.txt
   "$HOME/.venvs/personal-qwen/bin/python" -m pytest backend/tests -q
   ```
2. **前端依赖、测试与生产构建**：
   ```powershell
   cd frontend
   npm ci
   npm test
   npm run build
   ```
3. **模型与引擎核验（如尚未准备）**：
   ```bash
   bash scripts/build-llama.sh
   "$HOME/.venvs/personal-qwen/bin/python" scripts/download-qwen.py
   bash scripts/llama.sh --version
   ```
4. **账号与凭据核验**：
   - 全新空数据目录：执行 `"$HOME/.venvs/personal-qwen/bin/python" scripts/manage-accounts.py` 创建首个管理员；按需运行 `scripts/configure-cloud-key.py`。
   - 迁移旧数据目录：核对权限为 `0700`/`0600`，并可用 `scripts/backup-platform.py --verify` 核验快照完整性。
   - 使用 ECS 私有入口时：核对 `~/.config/personal-qwen/ecs.json` 与 `~/.ssh/personal-qwen/`（权限 `0700`/`0600`）。
5. **服务拉起与健康检查**：
   - Windows PowerShell 执行 `scripts/start-qwen.ps1`、`scripts/start-platform.ps1`（及可选 `scripts/start-ecs-links.ps1`），或在 WSL 前台分别运行 `serve-qwen.sh`、`serve-platform.sh`、`serve-ecs-link.sh`。
   - 检查 `http://127.0.0.1:8080/health`、`http://127.0.0.1:8010/api/health`（以及隧道启动后的 `http://127.0.0.1:8012/api/health`）。
   - 需要端到端推理确认时，再运行 `scripts/check-qwen.py` 与 `scripts/check-platform.py`。
