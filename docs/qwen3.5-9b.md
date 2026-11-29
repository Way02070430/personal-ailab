# Qwen3.5-9B 本地服务

原始模型是 [Qwen/Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)。本机使用 [Unsloth 发布的 GGUF 转换与量化文件](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF)，语言模型为 Q4_K_M（约 5.68GB），视觉组件为 F16（约 0.92GB）。这是同一模型的量化部署，精度与原始 BF16 权重存在差异。仓库版本、文件大小和 SHA256 固定在 `configs/qwen3.5-9b.json`。

服务入口：

- 聊天页面：<http://127.0.0.1:8080>
- API Base URL：`http://127.0.0.1:8080/v1`
- 模型 ID：`qwen3.5-9b`
- 健康检查：<http://127.0.0.1:8080/health>

当前配置为 32,768 tokens 上下文、单并发、全部模型层卸载到 GPU、图片输入开启。服务生成上限为 16,384 tokens；个人平台默认请求 12,288 tokens，可在页面调整。输入和输出合计仍受上下文限制，模型可在预算用完前结束。默认关闭思考，采样采用官方建议的非思考通用参数；配置文件中可查看具体值。

在 PowerShell 中启动后台服务：

```powershell
& 'D:\code\personal-qwen\scripts\start-qwen.ps1'
```

启动脚本返回后，模型还需加载。等待健康检查返回 `status: ok`：

```powershell
Invoke-RestMethod 'http://127.0.0.1:8080/health'
```

停止服务并释放显存：

```powershell
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/stop-qwen.py
```

启动脚本会创建隐藏的 WSL 进程，不会修改 Windows 开机启动。重启电脑或关闭 WSL 后，需要再次启动服务。服务本身只绑定本机回环地址 `127.0.0.1:8080`，不直接暴露到局域网或公网；云端 ECS 实例通过受限 SSH 反向隧道连接此端口（详见 [ECS 部署说明](ecs-deployment.md)）。

调用聊天接口：

```powershell
$taskBody = @{
    model = 'qwen3.5-9b'
    messages = @(@{ role = 'user'; content = '请用中文解释什么是 KV cache。' })
    max_tokens = 256
    stream = $false
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Uri 'http://127.0.0.1:8080/v1/chat/completions' -Method Post -ContentType 'application/json; charset=utf-8' -Body ([System.Text.Encoding]::UTF8.GetBytes($taskBody))
```

服务日志位于 `logs/qwen3.5-9b`，功能验证报告位于 `reports/qwen3.5-9b-smoke.json`。验证脚本会检查中文对话、SSE 流式输出和图片输入，记录请求耗时及服务端计时。这些短请求仅用于功能验收，不能代替系统性的质量与吞吐评测。

重新下载并校验模型：

```powershell
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/download-qwen.py
```

重新执行功能验证：

```powershell
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/check-qwen.py
```
