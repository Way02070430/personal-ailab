# 阿里云 ECS 部署进度

## 目标与预算

使用已购买的 ECS 经济型 e：2 vCPU / 2 GiB、3 Mbps 固定带宽、40 GiB 系统盘，杭州地域，Ubuntu 24.04 x86_64。服务器购买预算为 99 元/年，暂不加购云数据库、OSS、CDN 或 GPU 服务器。云端模型调用费用单独计算。

本地 RTX 5060 Ti 继续运行 llama.cpp。服务器已部署前端、FastAPI、SQLite、账号权限和云端模型 API 接入，本地模型通过受限 SSH 隧道连接。当前仅开放私有入口，域名公网入口尚未启用。

```text
浏览器 → Caddy / HTTPS → FastAPI → 云端模型 API
                            ├─ SQLite / 附件
                            └─ 加密隧道 → 本机 llama.cpp → GPU
```

资料检索继续暂缓。私有部署完成后，已开始推理基准和 C++ / CUDA 学习，测量与实验见 [性能学习记录](performance-learning.md)。

## 当前连接方式

本机已安装 Workbench CLI 并配置凭据。使用既有配置，不要将 AccessKey、配置文件或密钥内容复制到项目或聊天记录中。

PowerShell 中可通过绝对路径使用 CLI（避免新安装后的 PATH 尚未刷新）：

```powershell
& 'C:\Program Files\workbench\workbench.exe' list ecs --region cn-hangzhou
# 将 INSTANCE_ID 替换成列表中自己的实例 ID。
& 'C:\Program Files\workbench\workbench.exe' connect -i INSTANCE_ID --region cn-hangzhou
```

交互式连接登录成功后输入的 Linux 命令在服务器执行。项目中的 Windows / WSL 环境仍在本机。

## Docker 初始化

`scripts/provision-ecs.sh` 用于新 Ubuntu 24.04 主机，以 root 执行：

```bash
# 以下命令在服务器执行，脚本需先上传到对应路径。
DOCKER_APT_URL=https://mirrors.aliyun.com/docker-ce/linux/ubuntu \
  bash /opt/personal-qwen/setup/provision-ecs.sh
```

脚本使用签名的 Docker CE 软件源，安装 Engine、Buildx 和 Compose，设置 Docker 开机启动，并为新容器设置 local 日志驱动、单文件 10 MB、最多 3 个文件。它会重启 Docker，适用于当前尚无业务容器的新主机；已有业务后执行前需安排重启窗口。发现冲突的发行版 Docker 包时会停止，不会自动卸载。

本次服务器直连 Docker 下载站发生连接重置，因此选择阿里云维护的 Docker CE 镜像。软件包镜像与容器镜像仓库是两件事：软件安装成功不代表 Docker Hub 可访问。

参考：[Docker Ubuntu 安装说明](https://docs.docker.com/engine/install/ubuntu/)、[阿里云 Docker 安装说明](https://help.aliyun.com/zh/ecs/user-guide/install-and-use-docker)。

## 环境验收

2026-11-27 已完成：Docker Engine 29.10.1、Compose 5.8.0、Buildx 插件安装，Docker 服务已运行并设为开机启动，日志使用 local 驱动并限制每个容器为 10 MiB × 3。实际构建和 Compose 容器运行通过，输出 `personal-qwen-container-ok`；测试容器与网络已清理。安装后可用内存约 1.1 GiB，磁盘剩余约 31 GiB。证据见 `reports/ecs-environment.json`。

`scripts/check-ecs-docker.sh` 使用 Ubuntu 软件源中的 `busybox-static`，构建本地 scratch 测试镜像，验证 Docker 构建、Compose 配置、实际容器运行、服务状态和资源余量。无需拉取 Docker Hub 镜像，不映射应用端口。测试容器和网络运行后自动清理；保留带有明确名称的小型测试镜像，便于重验。

```bash
bash /opt/personal-qwen/setup/check-ecs-docker.sh
```

Docker Hub 连通性需要单独验证；不配置来源不明的公共加速站。后续应用镜像需要使用可验证的来源，或在本机构建后通过 `docker save` / `docker load` 传输。

## 私有部署验收与日常使用

本地已完成登录、个人会话与图片隔离、管理员配置/账号权限、首次改密、生成并发和普通成员云端次数/输出限制。原有 4 段对话、26 条消息已完整归属管理员。具体使用和限制见 [账号说明](accounts.md)。

2026-11-27 已部署并验证：

- Docker Compose 运行 FastAPI 与 Caddy，平台为非 root、只读根文件系统、单 worker；两容器内存限制分别为 768 MiB、128 MiB。空闲实测约 42 MiB、9.5 MiB，主机可用内存约 1 GiB。
- 云端 `/var/lib/personal-qwen` 保存账号、对话、图片、云端配置与凭据。已迁移 4 段对话、26 条消息、1 张图片，权限为目录 0700、数据库及凭据 0600、UID 10001。未复制旧登录会话；迁移临时数据包已从本机和服务器删除。
- 后续本地与云端数据独立，不自动同步；日常使用云端入口可避免记录分散。云端模型密钥的维护命令见管理员设置页。
- 实测真实代理链路的文字、图片、停止生成和持久化均通过；仅清理脚本自行创建的测试会话。云端连接只读取模型列表，本次部署未产生付费云端生成。
- 后端 30 项测试、前端生产构建、5 项公式测试通过。证据见 `reports/ecs-platform-smoke.json`、`reports/ecs-host-runtime.json`、`reports/ecs-link-restrictions.json`，界面见 `reports/ecs-platform-preview.png`。

PowerShell 在项目目录启动模型和私有隧道：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-qwen.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\start-ecs-links.ps1
```

云端私有入口为 <http://127.0.0.1:8012/>，账号 `admin` 使用已设置的密码。该地址访问的是 ECS 上的应用；本地原实例仍为 8010。无需启动本地 FastAPI 即可使用云端实例。

```text
本机浏览器 :8012 → SSH → ECS Caddy 127.0.0.1:18010
                           → FastAPI 127.0.0.1:18011 → 云端模型 API
                                └→ 127.0.0.1:18080 → SSH → 本机 llama.cpp :8080
```

本机需要开机且隧道运行才能使用此私有入口及本地模型。隧道断线每 10 秒重试；重新开机后需重新执行启动脚本。未来公网 HTTPS 启用后，云端模型模式不依赖本机开机。

模型专用 SSH 用户仅允许监听 ECS 回环 18080；查看专用用户仅允许连接 ECS 回环 18010。两者均禁止 shell 和其他端口转发，已做拒绝测试。私钥留在 WSL 的 `~/.ssh/personal-qwen/`，主机密钥通过既有 Workbench 会话核验。公网未开放应用 180xx 或 llama.cpp。

停止本项目的两条隧道：

```powershell
wsl -d Ubuntu-24.04 -- python3 /mnt/d/code/personal-qwen/scripts/stop-ecs-links.py
```

## 镜像和更新

Docker Hub 直连不可用；实际使用 Docker 官方发布者在 AWS ECR Public 的 Python 和 Caddy 镜像，并固定摘要，见 `Dockerfile` 与 `deploy/compose.yaml`。运行时的 18 个锁定 wheel 由本机准备、附哈希记录后上传，构建时关闭网络并使用 `pip --no-index` 安装，见 `reports/ecs-runtime-wheels.json`。

`scripts/package-ecs.py` 按白名单打包已构建前端、后端、部署配置和 wheel；服务器代码位于 `/opt/personal-qwen/app`。正常更新只上传源码包并构建、更新 Compose；保留 `/var/lib/personal-qwen`。`--data` 和 `deploy-initial-ecs.sh` 仅用于首次迁移，不应覆盖当前云端数据。更新前应在线备份两套 SQLite、图片及配置；定期备份和恢复演练仍待完成。

## 域名与尚待完成事项

用户已购买 `wang-ailab.cn`，实名认证通过，已提交 ICP 备案，等待审核。2026-11-27 首次查询曾返回 NXDOMAIN；后续 Google DNS 查询已能查到 `dns11.hichina.com`、`dns12.hichina.com`，尚无 A 记录。DNS 查询不能代替实名认证或备案状态核验。

杭州 ECS 的网站需完成 ICP 备案后才能对外提供访问，参见 [阿里云个人网站备案流程](https://help.aliyun.com/zh/icp-filing/basic-icp-service/getting-started/quick-start-for-icp-filing-for-personal-websites)。后续顺序：等待 ICP 备案审核通过 → 配置 A 记录指向 `<ECS 公网 IP>`（以阿里云控制台或本机 `~/.config/personal-qwen/ecs.json` 为准）→ 开放必要的 80/443 → 启用 Caddy HTTPS、安全 Cookie 并验证。

`deploy/compose.https.yaml` 已上传服务器，使用 `SITE_DOMAIN=wang-ailab.cn` 校验通过，缺少域名时会拒绝加载。当前未启用此覆盖配置，也未开放公网网站。启用 HTTPS 后仍需验证证书、登录、流式回复、停止生成和备案号展示。

还需核对已领取云备份的免费额度、备份目录、保留周期和超额规则；领取权益不代表已完成可恢复的应用备份。

## 在线备份与隔离恢复校验

2026-11-28 已复核 Compose 配置、两容器状态及云端至本地模型健康连接，ECS 可用内存约 1179 MiB。没有重启业务容器或启用公网配置。

已上传 `/opt/personal-qwen/setup/backup-platform.py`，用 SQLite online backup 抓取两套数据库，复制引用图片与云端配置/凭据，在独立目录恢复副本并验证 SHA256、SQLite 完整性、会话归属和附件。当前快照包含 1 个账号、4 段对话、36 条消息、1 张图片。副本移除了登录会话，实际登录会话保持不变；恢复后需要重新登录。快照目录及文件权限为 0700/0600。证据见 `reports/ecs-backup-verification.json`。

在服务器终端手动备份：

```bash
python3 /opt/personal-qwen/setup/backup-platform.py
# 使用上一条命令返回的实际目录复验：
python3 /opt/personal-qwen/setup/backup-platform.py --verify /var/lib/personal-qwen/backups/snapshot-YYYYMMDDTHHMMSSZ-ID
```

脚本不替换当前数据库，不自动删除旧备份，也未设置定时任务。本次只验证同机副本恢复；服务器丢失时同机备份无法提供灾难恢复，异机备份与云备份额度检查仍待完成。多数据库和附件不是跨文件原子快照；账号当前不支持删除，图片若在备份期间被删除会导致备份失败，届时应重试并检查结果。正式整库回滚仍需维护窗口停止写入、保留当前数据、恢复目录和权限后重启验收。
