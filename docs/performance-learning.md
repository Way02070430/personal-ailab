# 从当前服务开始学习 C++ 和 CUDA

## 第一轮测量：2026-11-28

机器为 RTX 5060 Ti 16 GiB、i5-13400F、32 GiB RAM；WSL2，CUDA Toolkit 12.8，llama.cpp Release / sm_120a。模型仍为锁定 SHA256 的 Qwen3.5-9B Q4_K_M，32K 上下文、单 slot、全部层卸载 GPU。本轮没有更换模型或修改生产推理参数。

新增脚本 `scripts/benchmark-inference.py`：使用原生 `/completion`，固定实际 token ID 输入长度、seed 42、贪心采样、强制产生 128 tokens，关闭输入缓存；预热不计入结果，各长度测 3 次取中位数。它不写聊天数据库、不调用云端 API。此处生成内容不做质量评估，也不代表聊天模板、图片或多人并发的完整性能。

| 输入 tokens | 首段可见文字 ms | 输入处理 tokens/s | 逐 token 生成 tokens/s |
| --- | ---: | ---: | ---: |
| 256 | 117.8 | 2198.8 | 60.77 |
| 2048 | 645.8 | 3179.3 | 59.92 |
| 8192 | 2477.4 | 3310.6 | 58.40 |

原始结果含每轮计时及运行配置，见 `reports/inference-baseline.json`。`first_content_ms` 是客户端收到第一段非空文字的时间，可能晚于内部第一个 token。服务端的 `prompt_ms` 与 `predicted_ms` 分开记录。128-token 样本不能精确预测万 token 长输出的速度和显存变化；按 60 tokens/s 粗估，1 万 tokens 单是生成就要约 167 秒。

健康请求复用连接的 10 次 RTT 中位数：引擎约 0.59 ms，本地平台约 1.29 ms，云端私有入口约 28.32 ms。这里只测健康接口，不能把差值当作完整流式聊天的代理开销；生成链路有两条 SSH 隧道、排队、SQLite 和 SSE 行为。现有完整链路功能验收见 `reports/ecs-platform-smoke.json`。

## 已验证的缓存效果

`--prefix-reuse-only` 对同一段 2048-token 输入连续比较：每对先关闭缓存，再打开缓存，输出均为 128 tokens；共 3 对。冷请求首段文字中位数约 634.05 ms，重复前缀请求约 49.36 ms，减少约 92.2%；服务端报告复用了 2044 tokens。证据为 `reports/prefix-cache-experiment.json`。

这是已有引擎前缀缓存的受控演示，没有新写 GPU kernel，也没有证明普通聊天整体加速了 12 倍。已有引擎默认允许缓存；命中需要前缀 token 一致、状态仍可复用。当前只有一个 slot，切换用户或会话可能影响缓存命中。下一步应比较真实技术问答的连续追问、切换会话、长历史，再决定是否改应用。

## 如何沿着实际源码学 C++

先区分两段工作：prefill 一次处理一批输入 token；decode 每轮产生后续 token。相同的权重矩阵，参与运算的 token 数量不同，算术复用、访存和 kernel 选择也会变化。

按本项目锁定 commit 阅读，而非照着别的版本的行号找：

1. `third_party/llama.cpp/tools/server/server-context.cpp`：搜索 `llama_decode`。先理解请求如何变成 batch、slot 怎样调度，输入处理和生成怎样共用引擎。
2. `third_party/llama.cpp/src/llama-context.cpp`：搜索 `llama_decode`、`ggml_backend_sched_graph_compute_async`。画出 batch 到计算图、后端调度的调用关系。学习 `std::unique_ptr`、对象生命周期、返回状态和异步执行。
3. `third_party/llama.cpp/src/models/qwen35.cpp`：看 `graph::graph`、`build_layer_attn_linear`、`build_layer_ffn`。当前 Qwen3.5 路径混合 gated delta net 线性注意力和完整注意力，不能把所有层都按传统完整 KV cache 理解。
4. `third_party/llama.cpp/ggml/src/ggml-cuda/ggml-cuda.cu`：看 `ggml_cuda_mul_mat`。记录 `src0/src1/dst`、`ne` 形状与 `nb` 字节步长，以及 MMVF/MMVQ/MMQ/cuBLAS 的分支条件；不要只凭模型名字猜实际执行分支。
5. `third_party/llama.cpp/ggml/src/ggml-cuda/mmvq.cu`：搜索 `mul_mat_vec_q`、`ggml_cuda_kernel_launch`。理解模板参数、量化数据、线程布局、归约；MMQ 路径再看 `mmq.cu` 和 `mmq-config-blackwell.cuh`。

本轮没有改动第三方源码。以后修改 kernel 时，先在自己实验目录验证数学结果、边界和性能，再决定是否接入引擎；不直接覆盖当前运行版本。

## 第一份亲手可运行的 CUDA 实验

实验代码：`labs/cuda-memory/access.cu`。两个版本执行相同的 `output[index] = input[index] + 1`，仅改变相邻线程对应的索引。它是显存访问练习，不是量化矩阵乘法实现。

输入和输出各 128 MiB，大于本机报告的 32 MiB L2；额外占用显存约 256 MiB。256 线程/block，每种布局 7 组，每组计时 20 次，交替顺序；CUDA event 测 GPU 区间，传输与 CPU 全量验证不计入 kernel 时间。每组检查所有输出，内存用 RAII 管理，失败时报告 CUDA 错误。

| 访问方式 | 单次中位数 ms | 有效带宽 GB/s |
| --- | ---: | ---: |
| 相邻线程访问相邻 float | 0.724 | 370.71 |
| 相邻线程跨 32 个 float | 20.791 | 12.91 |

有效带宽定义为 `(读字节数 + 写字节数) / 耗时`，不等于硬件计数器测到的 DRAM 实际流量。相邻访问约快 28.7 倍，原因需要结合合并访存与访问事务理解；不能把这个倍率写成 Qwen 推理加速。方法参考 [NVIDIA CUDA Best Practices Guide](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html) 的计时、带宽和 coalesced access 章节。

在 PowerShell 重跑：

```powershell
wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python /mnt/d/code/personal-qwen/scripts/benchmark-inference.py
wsl -d Ubuntu-24.04 -- /home/pc/.venvs/personal-qwen/bin/python /mnt/d/code/personal-qwen/scripts/benchmark-inference.py --prefix-reuse-only --report /mnt/d/code/personal-qwen/reports/prefix-cache-experiment.json
wsl -d Ubuntu-24.04 -- bash /mnt/d/code/personal-qwen/scripts/run-cuda-memory.sh
```

不要在聊天生成、游戏或其他 GPU 计算同时运行时比较数字。报告会覆盖同名文件；对照实验请为基准脚本传不同 `--report`，CUDA 实验则先另存原始报告。

先亲手完成这些小练习，每次只改一个变量：

1. 用纸算出 `tid=0..31` 在 stride 1 和 32 时对应的地址。解释为什么所有元素恰好写一次、为什么没有数据竞争。
2. 把 block 从 256 改为 128，再改成 512，记录 7 组中位数和范围，检查所有输出仍正确。不能只比较一次运行。
3. 解释为何 `cudaEventSynchronize` 必不可少，为什么只用 CPU 时钟包住 launch 会低估 GPU 工作时间。
4. 解释 `DeviceBuffer` 为什么禁用复制，析构函数为什么不抛异常。再解释 `const float*` 和 `float* const` 的差别。
5. 回到 `ggml_cuda_mul_mat`，说明为什么“一次处理 2048 token”和“逐个生成 token”可能选择不同计算实现。实际分支需要 profiler 或日志确认。

## 下一轮优化的证据门槛

当前可以确认长输入增加 prefill 等待、生成阶段约 60 tokens/s，前缀命中能减少重复输入处理。显存访问成本是值得验证的假设，但还不能断言生成已被显存带宽限制。

- **2026-11-28 历史阻塞**：CUDA 12.8 附带的旧版 `nsys 2024.6.2`（`CUPTI_ERROR_INVALID_DEVICE`）与 `ncu 2025.1.1`（`LibraryNotLoaded`）不支持驱动 `621.01` 暴露的 CUDA 13.5 接口。
- **2026-12-02 已打通独立小实验 Profiling（未改动 CUDA 12.8 或驱动 `621.01`）**：
  - 在 WSL2 并存安装独立版 `/opt/nvidia/nsight-systems/2026.1.3/bin/nsys` 与 `/opt/nvidia/nsight-compute/2026.2.1/ncu`，并在 Windows NVIDIA 控制面板开启「允许所有用户访问 GPU 性能计数器」。
  - `nsys 2026.1.3` 在 `labs/cuda-memory/access` 上成功抓取全部 322 次 `copy_add` CUDA kernel 调用（Min `0.676 ms` / Max `26.039 ms`）。
  - `ncu 2026.2.1` 实测硬件计数器对照（理论读写 `268.4 MB`）：
    - `stride=1` 合并访存：真实 `dram__bytes.sum = 272.4 MB`（理论的 `1.01×`）、`dram__throughput = 88.17%`、`gpu__time_duration = 0.690 ms`、`sm__warps_active = 84.76%`、`L2 命中率 0.07%`。
    - `stride=32` 跨步访存：真实 `dram__bytes.sum = 3,556.8 MB`（流量放大 **`13.1×`**）、`dram__throughput = 38.07%`、`gpu__time_duration = 24.566 ms`（慢 `35.6×`）、`sm__warps_active = 79.70%`、`L2 命中率 5.59%`。
  - 实测证据见 `reports/profiling-status.json`。
- **2026-12-02 引擎维护窗口实测（`Qwen3.5-9B Q4_K_M`，`llama-bench -ngl 99`，零源码改动）**：
  - **Prefill（`pp2048`，`2998.91 tokens/s`）**：`nsys 2026.1.3` 显示 `mul_mat_q`（`mmq.cu`）占 **82.1%**（`Q4_K` 55.4%、`Q5_K` 14.2%、`Q6_K` 11.9%、`Q8_0` 0.6%），Gated Delta Net MMA 占 **4.8%**，`quantize_mmq_q8_1` 占 **3.0%**，`flash_attn_ext_f16` 占 **1.2%**。`ncu 2026.2.1` 实测 Top-1 `mul_mat_q<Q4_K, fused=1>` 的 DRAM 峰值利用率仅 **12.06%**、L2 命中率高达 **89.21%**、SM 利用率 **50.46%**、Occupancy **16.68%**——属于典型的计算与片上复用主导。
  - **Decode（`tg128`，`61.20 tokens/s`，启用 `--cuda-graph-trace=node` 展开全部 129 次图内节点）**：`mul_mat_vec_q`（`mmvq.cu`）独占总 GPU 时间的 **90.1%**（`Q4_K` 49.3%、`Q6_K` 25.2% 含 `lm_head`、`Q5_K` 14.6%、`Q8_0` 1.0%），`quantize_q8_1` 占 **2.8%**，`rms_norm_f32` 占 **1.7%**，Gated Delta Net + `ssm_conv` 占 **1.0%**，短上下文 `flash_attn_ext_vec` 仅占 **0.4%**。
  - **`ncu 2026.2.1` 实锤 Decode 显存带宽瓶颈**：Decode Top-1 `mul_mat_vec_q<Q4_K, fused=1>`（Grid `12288`）在 `152.86 µs` 内读写 `63.90 MB`，持续物理带宽约 **418.0 GB/s**，**DRAM 峰值利用率已高达 93.43%**（RTX 5060 Ti 理论峰值 448 GB/s），而 SM 算力利用率仅 **46.41%**（L2 命中率 32.76%、Occupancy 77.10%）。按 `5.67 GB` 权重体积估算，单请求逐 token 解码的物理显存带宽绝对天花板约 `79 tokens/s`（90% 有效带宽约 `71 tokens/s`），当前 `61–63 tokens/s` 已达物理硬件上限约 80%。
  - 完整实测证据见 `reports/engine-profiling.json`。
  - **基于证据的下一步工程结论**：在保持 `Q4_K_M` 精度不变的前提下，手改已压榨至 93.4% 显存带宽的 `mmvq.cu` 收益天花板极低；若要追求真实可感知的端到端速度提升，应优先评估**减少每 token 权重读取次数或提升前缀复用**的系统级路径（如 Speculative Decoding 投机解码、长对话缓存策略、真实多轮场景评测），而非盲改 `mmvq` 微内核。

拿到引擎算子证据之后：按耗时占比选择一个算子，先读懂 C++ 调度和 CUDA kernel；修改后用相同输入、输出长度、精度和预热规则 A/B 比较，并检查正确性。参数或 kernel 的微基准提升之后，还要回到真实平台测端到端收益。没有质量评测时，不用更低量化精度换来的速度宣称“无损优化”。
