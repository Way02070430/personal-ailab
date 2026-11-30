# AI Lab（Personal Qwen）启动、关闭与使用手册

本手册面向日常使用与本机运维，提供可直接复制执行的启停命令、界面功能速查与常见问题排查。架构设计与专题细节另见 [平台说明](platform.md)、[登录与权限](accounts.md)、[云端模型说明](cloud-models.md) 与 [ECS 部署说明](ecs-deployment.md)。

---

## 1. 服务与端口速览

| 服务 | 访问地址 | 作用 | 是否必开 |
| --- | --- | --- | --- |
| **本地推理引擎（llama.cpp）** | `http://127.0.0.1:8080` | 运行本地 `Qwen3.5-9B`（占用约 6 GiB 显存） | 使用本地模型或给 ECS 提供本地算力时开启；**只用云端 API 时可不开** |
| **本机平台（FastAPI + 前端）** | `http://127.0.0.1:8010/` | 本机浏览器访问入口（账号、历史、图片、云端代理） | 本机使用时开启 |
| **ECS 私有隧道（可选）** | `http://127.0.0.1:8012/` | 访问杭州 ECS 云端实例（与本机 `:8010` 数据**独立不同步**） | 仅访问云端实例时开启 |

> 本机重启或 WSL 关闭后服务不会自动启动，按需手动拉起即可。

---

## 2. 启动服务

### 方式 A：Windows PowerShell 一键后台启动（推荐，任意目录可执行）

```powershell
# 1. 启动本地 Qwen3.5-9B 推理服务（:8080；只用云端 API 可跳过）
powershell -ExecutionPolicy Bypass -File D:\code\personal-qwen\scripts\start-qwen.ps1

# 2. 启动本机 AI Lab 平台（:8010）
powershell -ExecutionPolicy Bypass -File D:\code\personal-qwen\scripts\start-platform.ps1

# 3. （可选）需要访问杭州 ECS 云端私有入口（:8012）时再执行：
powershell -ExecutionPolicy Bypass -File D:\code\personal-qwen\scripts\start-ecs-links.ps1
```

### 方式 B：WSL 终端前台启动（适合边看实时日志边调试）

在 WSL（`Ubuntu-24.04`）中开不同终端窗口分别运行：

```bash
cd /mnt/d/code/personal-qwen
bash scripts/serve-qwen.sh       # 窗口 1：本地模型 :8080
bash scripts/serve-platform.sh   # 窗口 2：本机平台 :8010
```

### 验证是否启动成功（PowerShell）

本地模型加载到显存约需 **10～20 秒**，随后可探活确认：

```powershell
Invoke-RestMethod http://127.0.0.1:8010/api/health   # 预期返回 status: ok
Invoke-RestMethod http://127.0.0.1:8080/health       # 预期返回 status: ok（若启动了本地模型）
```

确认无误后，浏览器打开 `http://127.0.0.1:8010/`。

---

## 3. 关闭服务（释放端口与显存）

### 在 Windows PowerShell 中关闭

```powershell
# 停止本机平台（:8010）
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/stop-platform.py

# 停止本地 Qwen3.5-9B 模型（:8080，释放 GPU 显存）
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/stop-qwen.py

# （若开启了 ECS 隧道）停止隧道
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/stop-ecs-links.py
```

### 在 WSL 终端中关闭

```bash
cd /mnt/d/code/personal-qwen
python3 scripts/stop-platform.py
python3 scripts/stop-qwen.py
python3 scripts/stop-ecs-links.py
```

> 停止脚本会校验 `/proc/<pid>` 进程身份，避免误杀其他无关进程。

---

## 4. 日常使用指南（AI Lab 界面）

### 4.1 登录与账号管理

- 本平台**无公开注册**，由管理员在左下角 **头像菜单 → 账号管理** 为同学创建独立账号（每位成员的会话与图片严格隔离）。
- 同学首次登录会被强制要求修改初始密码（12～128 位）；修改密码后所有设备需重新登录。
- 若迁移到全新空数据目录，需先在终端初始化首个管理员（隐藏输入密码，不写入命令行参数）：
  ```powershell
  wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python /mnt/d/code/personal-qwen/scripts/manage-accounts.py
  ```

### 4.2 本地模型与云端模型切换

- 点击左侧栏底部 **模型卡片** 或输入框左下角 **模型名称按钮**，打开 **“模型与连接”**：
  - **本地模型**：`Qwen3.5-9B`（32K 上下文、支持图文、默认输出上限 12,288 / 最大 16,384 tokens）。
  - **云端模型**：管理员填写 API Base URL（须 HTTPS）、模型 ID、上下文与输出预算后点击 **保存配置**；再在终端运行命令隐藏写入后端密钥：
    ```powershell
    wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python /mnt/d/code/personal-qwen/scripts/configure-cloud-key.py
    ```
    随后点击 **测试连接**（仅拉取模型列表，不发起聊天生成），验证通过后即可切换到云端新建对话。
  - 普通成员使用云端模型时，单次输出上限锁定为 `2,048 tokens`，每日限额 `10 次`（按 UTC 日期统计）；本地模型不受日次数限制。

### 4.3 高效交互功能

- **深色 / 浅色模式**：左下角 **头像菜单 → 外观主题**，支持 `浅色` / `深色` / `系统` 三态切换并持久化。
- **图片提问（3 种方式）**：点击输入框左下角图片图标、直接 **`Ctrl + V` 粘贴截图**，或**拖拽图片到输入框**（支持 PNG / JPEG / WebP，≤ 6 MB）。
- **代码块操作**：回答完成后自动语法高亮，每个代码块右上角带语言标签与 **“复制”** 一键复制按钮。
- **会话操作**：右上角 `…` 菜单支持 **重命名**、**导出 Markdown（`.md`）** 与 **删除对话**；生成中途点击红色停止按钮可立即中断并保留已生成内容。

### 4.4 键盘快捷键

| 快捷键（Win / Linux） | 快捷键（macOS） | 功能 |
| --- | --- | --- |
| `Enter` | `Enter` | 发送消息 |
| `Shift + Enter` | `Shift + Enter` | 输入框换行 |
| `Ctrl + K` | `⌘ + K` | 聚焦历史对话搜索框 |
| `Ctrl + Shift + O` | `⌘ + Shift + O` | 新建对话 |
| `Ctrl + /` | `⌘ + /` | 打开 / 关闭快捷键帮助面板 |
| `Esc` | `Esc` | 关闭当前弹窗、菜单或手机端侧边栏 |

---

## 5. 常见维护与排障速查

- **页面提示“本地模型未连接”**：说明 `:8080` 未启动或仍在加载权重；执行 `start-qwen.ps1` 等待约 15 秒后，点击横幅上的 **“重新连接”** 即可。
- **启动脚本提示端口已被占用**：服务已在运行，无需重复启动；如需重启请先运行对应 `stop-*.py`。
- **查看运行日志**：
  - 平台日志：`D:\code\personal-qwen\logs\platform\`
  - 模型日志：`D:\code\personal-qwen\logs\qwen3.5-9b\`
  - 隧道日志：`D:\code\personal-qwen\logs\ecs\`
- **更新代码后的全量复验命令**：
  ```powershell
  # 后端 + 脚本全量测试（WSL）
  wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python -m pytest /mnt/d/code/personal-qwen/backend/tests -q

  # 前端全量测试与生产构建（构建完成后刷新 :8010 即生效，无需重启平台）
  Set-Location D:\code\personal-qwen\frontend
  npm test
  npm run build
  ```
