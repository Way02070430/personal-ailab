# 本地学习平台第一版

访问 http://127.0.0.1:8010 。前端 Vue 3 + TypeScript + Vite，后端 FastAPI，SQLite 保存会话；后端向本机 llama.cpp 的 8080 端口转发流式请求。

本版支持文字和单张图片问答、停止生成、历史会话恢复、标题搜索、重命名、删除、复制回答、Markdown 与 LaTeX 公式渲染和 Markdown 导出。模型为 Qwen3.5-9B Q4_K_M，上下文 32,768 tokens，关闭思考模式。平台默认单次输出预算 12,288 tokens，可在模型信息中调至 16,384；旧版浏览器保存的短预算首次升级会迁移至新默认值。预算是上限，模型可以自然提前结束。

## 日常启动

在项目目录的 Windows PowerShell 中执行；两个服务独立运行，不会设为开机启动：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-qwen.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\start-platform.ps1
```

若模型已经运行，只启动平台。平台启动脚本检测端口占用；健康检查分别为 `http://127.0.0.1:8080/health` 和 `http://127.0.0.1:8010/api/health`。模型连通情况见 `/api/status`。

停止服务：

```powershell
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/stop-platform.py
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/stop-qwen.py
```

## 安装与构建

WSL Ubuntu 中：

```bash
cd /mnt/d/code/personal-qwen
python3 -m venv ~/.venvs/personal-qwen
~/.venvs/personal-qwen/bin/python -m pip install -r backend/requirements.lock.txt
```

Windows PowerShell 中（Node.js 22.12+）：

```powershell
cd D:\code\personal-qwen\frontend
$env:npm_config_cache = 'D:\code\personal-qwen\.cache\npm'
npm ci
npm run build
```

开发前端可运行 `npm run dev`，Vite 将 `/api` 代理至 8010。生产构建由 FastAPI 同端口提供，修改前端后重新构建即可，修改后端需重启平台。运行测试：

```powershell
wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python -m pytest /mnt/d/code/personal-qwen/backend/tests -q
```

服务运行后，`python scripts/check-platform.py` 用真实模型检查文字、图片、停止生成和数据保存；脚本仅清理自己创建的测试会话，结果写入 `reports/platform-smoke.json`。`python scripts/check-long-output.py` 通过平台生成万 token 级长回答并核对数据库保存，证据写入 `reports/platform-long-output.json`。前端目录运行 `npm test` 检查公式语法、代码块隔离及流式未闭合公式。

## 数据与行为

- SQLite：`/home/pc/.local/share/personal-qwen/platform/app.sqlite3`；图片位于同目录 `images/`。WSL 虚拟磁盘已在 D 盘。日志位于项目 `logs/platform/`。
- 可通过 `PERSONAL_QWEN_DATA_DIR` 修改数据目录，通过 `PERSONAL_QWEN_MODEL_URL` 修改推理服务地址；在 WSL 启动进程环境中设置。
- 正常完成、用户停止和模型错误均保存状态。流式内容约每 0.8 秒检查点保存；异常退出后，正在生成的记录会恢复为“已停止”，可能损失最后一个检查点之后的内容。
- 模型异常回合不进入后续上下文；已停止且有正文的回答可进入上下文。输入、历史和回答共用 32K 上下文，超限时提示新建对话，当前不自动裁剪或摘要。
- 图片能力来自运行中 llama.cpp 的 `/props`，页面不再硬编码为支持。纯粹询问“你可以识图吗”等能力问题时，平台直接依据该状态回答。历史记录中的旧回答保留原文；普通开放式回答仍由模型生成。
- KaTeX 在本地渲染 `$...$`、`$$...$$`、`\(...\)` 和 `\[...\]`，保留代码块中的原文；刷新后旧会话的合法公式也会重新渲染。暂不支持 KaTeX 语法之外的完整 LaTeX 宏包。
- 图片接受 PNG/JPEG/WebP，每张至多 6MB、2000 万像素，转为 PNG 并缩放至最长边 2048。删除会话会删除对应图片。Markdown 导出保留文字，图片仅有占位说明。

## 当前边界

本地实例只绑定 `127.0.0.1:8010`；云端实例已部署 Docker Compose、Caddy、账号隔离和受限推理隧道，目前通过本机 <http://127.0.0.1:8012> 私有访问，域名备案和公网 HTTPS 尚待完成，详见 [ECS 部署](ecs-deployment.md)。本地与云端数据库独立，迁移后产生的记录不自动同步。账号使用见 [账号说明](accounts.md)，DeepSeek 配置与密钥维护见 [云端接入](cloud-models.md)。共享知识库、资料检索引用按用户选择暂时跳过。当前技术问答基于模型知识和会话输入，不会自动检索个人资料。

性能数字来自 llama.cpp 的返回值；首 token 时间包含请求准备与排队。它们用于日常观察，正式推理优化还需固定数据集和独立基准测试。
