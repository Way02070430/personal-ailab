# CUDA memory access lab

Run from Windows PowerShell:

```powershell
wsl -d Ubuntu-24.04 -- bash /mnt/d/code/personal-qwen/scripts/run-cuda-memory.sh
```

The standalone executable uses about 256 MiB of additional GPU memory, verifies every output, and compares contiguous and strided access using CUDA events. Build artifacts stay in the WSL cache; results go to `reports/cuda-memory.json`. It does not modify the running model or llama.cpp.

Read `docs/performance-learning.md` for the measured baseline, limitations and hands-on exercises. Start by tracing the first warp's indices in `copy_add`, then change only the block size and repeat the measurements. The experiment is a memory access demonstration, not a model speedup.
