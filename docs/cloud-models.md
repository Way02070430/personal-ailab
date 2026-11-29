# 本地与云端切换

在本地实例 http://127.0.0.1:8010 或云端私有入口 http://127.0.0.1:8012 点击输入框旁的模型名称，进入“模型与连接”。本地模型保持 Qwen3.5-9B，云端支持使用 Bearer 密钥、`POST /chat/completions` 和 SSE 流式响应的兼容接口。

## 当前 DeepSeek 配置

- Base URL：`https://api.deepseek.com`
- 模型：`deepseek-flash`；显示名称 DeepSeek Flash。
- 关闭思考模式，云端默认输出预算 2,048 tokens；需要长回答时可以在界面调整至最高 16,384。
- 本地默认输出预算仍为 12,288 tokens，与云端分别保存。
- 上下文与图片能力根据服务商文档配置；“测试连接”读取模型列表，不会进行付费生成。

部署时只进行了 1 次真实云端短测试，输出预算 32 tokens，实际返回 `OK`，用量为 168 输入、1 输出 token，证据见 `reports/deepseek-connection.json`。其他兼容性测试使用模拟服务，没有消耗 DeepSeek 生成额度。

模型名称、支持能力及思考参数以 [DeepSeek 官方文档](https://api-docs.deepseek.com/) 和 [思考模式说明](https://api-docs.deepseek.com/guides/thinking_mode/) 为准。云端配置中的上下文、最大输出和图片开关是显式配置，不应把所有兼容服务视为具有相同能力。

## 使用

1. 在“云端模型”页检查地址、模型和预算；修改后点击“保存配置”。Base URL 填接口根路径，程序会在末尾追加 `/models` 或 `/chat/completions`，不要填完整的聊天接口地址。
2. 点击“使用云端模型并新建对话”。当前本地会话保留，历史不会自动复制过去。
3. 云端会发送当前云端会话的问题和历史，可能产生服务商费用；页面会持续标注“云端模式”。
4. 切回本地同样新建对话。打开历史会话时自动使用该会话所属的服务，单条回答记录实际 provider 和 model ID。

云端失败只显示错误并保存已收到的正文，不自动重试，也不自动切到其他模型。输出达到预算时会提示，可自行要求继续。

## 更换或清除密钥

先在界面保存服务地址和模型，然后在 PowerShell 运行以下命令；终端隐藏输入，勿将密钥放进命令参数或代码：

```powershell
wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python /mnt/d/code/personal-qwen/scripts/configure-cloud-key.py
```

清除后端已保存的密钥：

```powershell
wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python /mnt/d/code/personal-qwen/scripts/configure-cloud-key.py --clear
```

配置和凭据分别位于 WSL 数据目录的 `cloud-config.json`、`cloud-credential.json`，文件权限为 0600。凭据是仅当前 Linux 用户可读的本地明文文件，未使用系统凭据库。后端只向浏览器返回“是否配置”，不返回密钥。它们均位于项目目录之外，随 WSL 虚拟磁盘存放在 D 盘。

以上 PowerShell 命令只修改本地实例。云端实例的凭据已迁移到 ECS `/var/lib/personal-qwen/`，权限 `0600`、UID 10001；修改云端密钥需在服务器终端执行以下命令，或使用管理员设置页展示的命令。两端配置不自动同步。

```bash
docker compose -f /opt/personal-qwen/app/deploy/compose.yaml exec platform python scripts/configure-cloud-key.py
```

密钥绑定 Base URL；更换地址后需要重新配置，旧密钥不会发送到新地址。现有云端会话绑定地址和模型组合，这两者变化后必须新建云端会话。轮换同一地址的密钥不必重启后端，返回页面刷新配置即可。

## 通用兼容边界与排查

- `stream_options.include_usage` 可在界面关闭，以适应不支持用量统计参数的服务。未返回 token 用量时不伪造数字。
- 思考模式为“服务商默认”时不发送额外参数；DeepSeek 的关闭／开启选项会发送 `thinking.type`，其他服务需先核对其文档。
- 有些服务不提供 `/models`，会提示未验证，但完成配置后仍可自行发起聊天。
- 支持标准 `[DONE]` 结束；云端也接受返回明确 `finish_reason` 后正常关闭的流。断流保留部分内容，停止会关闭上游请求。
- 401/403 检查密钥与权限；429 检查额度和限流；400/422 检查预算、图片、思考和统计参数；404 检查根路径和模型名。
- 云端连接沿用 WSL 的 HTTP(S) 代理环境，本地 llama.cpp 连接不走环境代理。所有连接校验 TLS，凭据不随 HTTP 重定向转发。
- 当前只支持一个可配置云端连接，不含工具调用、文件 API、自动搜索或多服务自动路由。

后端测试：`python -m pytest backend/tests -q`（在已安装项目依赖的 WSL 环境运行）。隔离的兼容性检查：

```powershell
wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python /mnt/d/code/personal-qwen/scripts/check-cloud.py
```

该脚本启动临时本机模拟服务，使用虚构凭据和临时数据库，检查真实 HTTP 请求和本地／云端路由，不调用付费云端。
