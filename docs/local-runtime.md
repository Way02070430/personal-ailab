# 本地推理引擎

项目使用 WSL2 Ubuntu 24.04 中的 llama.cpp CUDA 构建。源码版本和构建目标记录在 `configs/llama-cpp.lock.json`。源码位于 `third_party/llama.cpp`；编译缓存位于 Linux 用户目录下的 `.cache/personal-qwen/llama.cpp/<commit>/cuda-release`，随 Ubuntu 虚拟磁盘存放在 D 盘。

在 PowerShell 中重新构建：

```powershell
wsl -d Ubuntu-24.04 -- bash /mnt/d/code/personal-qwen/scripts/build-llama.sh
```

在 PowerShell 中查看引擎版本、帮助和设备：

```powershell
wsl -d Ubuntu-24.04 -- bash /mnt/d/code/personal-qwen/scripts/llama.sh --version
wsl -d Ubuntu-24.04 -- bash /mnt/d/code/personal-qwen/scripts/llama.sh --help
wsl -d Ubuntu-24.04 -- bash /mnt/d/code/personal-qwen/scripts/llama.sh cli --list-devices
```

统一入口 `llama` 提供 `cli`（交互）、`serve`（HTTP 服务）和 `bench`（性能测试）等子命令。构建也保留独立的 `llama-cli`、`llama-server` 和 `llama-bench` 程序。当前模型部署说明见 [Qwen3.5-9B 本地服务](qwen3.5-9b.md)。

构建使用 GCC/G++ 13.3、CUDA Toolkit 12.8、CMake 3.28.3 和 Ninja 1.11.1，采用 Release 配置，启用 CUDA 和 HTTPS，CUDA 架构为 `120a`。默认并行编译数为 4，可通过 `BUILD_JOBS` 调整。配置与编译日志保存在 `logs/llama-cpp`。
