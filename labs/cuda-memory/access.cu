#include <cuda_runtime.h>

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

void check(cudaError_t status) {
    if (status != cudaSuccess) throw std::runtime_error(cudaGetErrorString(status));
}

// Unique ownership prevents double-free when an exception interrupts the experiment.
struct DeviceBuffer {
    float* data = nullptr;
    explicit DeviceBuffer(std::size_t bytes) { check(cudaMalloc(&data, bytes)); }
    ~DeviceBuffer() { if (data) cudaFree(data); }
    DeviceBuffer(const DeviceBuffer&) = delete;
    DeviceBuffer& operator=(const DeviceBuffer&) = delete;
};

struct Event {
    cudaEvent_t value;
    Event() { check(cudaEventCreate(&value)); }
    ~Event() { cudaEventDestroy(value); }
    Event(const Event&) = delete;
    Event& operator=(const Event&) = delete;
};

__global__ void copy_add(const float* input, float* output, std::size_t count, unsigned stride) {
    const std::size_t tid = blockIdx.x * static_cast<std::size_t>(blockDim.x) + threadIdx.x;
    if (tid >= count) return;
    // A permutation: every element is read and written exactly once in either layout.
    const std::size_t index = (tid % (count / stride)) * stride + tid / (count / stride);
    output[index] = input[index] + 1.0f;
}

void ensure_vram_headroom(std::size_t array_bytes) {
    std::size_t free_bytes = 0;
    std::size_t total_bytes = 0;
    check(cudaMemGetInfo(&free_bytes, &total_bytes));
    if (free_bytes < 2 * array_bytes + 256 * 1024 * 1024) {
        throw std::runtime_error("Need 512 MiB free VRAM; leave the running model intact.");
    }
}

std::vector<float> make_initial_host_data(std::size_t count) {
    std::vector<float> host(count);
    for (std::size_t i = 0; i < count; ++i) {
        host[i] = static_cast<float>(i % 97) * 0.25f;
    }
    return host;
}

void verify_host_output(const std::vector<float>& host) {
    for (std::size_t i = 0; i < host.size(); ++i) {
        const float expected = static_cast<float>(i % 97) * 0.25f + 1.0f;
        if (host[i] != expected) throw std::runtime_error("Output verification failed");
    }
}

float benchmark_single_layout(
    const DeviceBuffer& input,
    DeviceBuffer& output,
    std::vector<float>& host,
    std::size_t count,
    unsigned blocks,
    unsigned threads,
    unsigned stride,
    int repeats,
    Event& start,
    Event& stop
) {
    for (int i = 0; i < 3; ++i) copy_add<<<blocks, threads>>>(input.data, output.data, count, stride);
    check(cudaGetLastError());
    check(cudaDeviceSynchronize());
    check(cudaEventRecord(start.value));
    for (int i = 0; i < repeats; ++i) copy_add<<<blocks, threads>>>(input.data, output.data, count, stride);
    check(cudaGetLastError());
    check(cudaEventRecord(stop.value));
    check(cudaEventSynchronize(stop.value));
    float elapsed_ms = 0;
    check(cudaEventElapsedTime(&elapsed_ms, start.value, stop.value));
    check(cudaMemcpy(host.data(), output.data, count * sizeof(float), cudaMemcpyDeviceToHost));
    verify_host_output(host);
    return elapsed_ms / repeats;
}

void print_json_report(
    const cudaDeviceProp& device,
    std::size_t count,
    std::size_t bytes,
    unsigned threads,
    int repeats,
    const std::vector<float> (&samples)[2]
) {
    std::cout << "{\"device\":\"" << device.name << "\",\"elements\":" << count
              << ",\"bytes_per_array\":" << bytes << ",\"l2_bytes\":" << device.l2CacheSize
              << ",\"block_threads\":" << threads << ",\"repeats_per_sample\":" << repeats
              << ",\"samples_per_layout\":7,\"kernel_only\":true,\"verified_all_elements\":true,\"layouts\":[";
    for (int layout = 0; layout < 2; ++layout) {
        auto sorted = samples[layout];
        std::sort(sorted.begin(), sorted.end());
        const float median_ms = sorted[sorted.size() / 2];
        if (layout) std::cout << ',';
        std::cout << "{\"stride\":" << (layout == 0 ? 1 : 32)
                  << ",\"median_ms\":" << median_ms
                  << ",\"effective_gb_s\":" << (2.0 * bytes / (median_ms / 1000.0) / 1e9)
                  << ",\"samples_ms\":[";
        for (std::size_t i = 0; i < samples[layout].size(); ++i) {
            if (i) std::cout << ',';
            std::cout << samples[layout][i];
        }
        std::cout << "]}";
    }
    std::cout << "]}\n";
}

int main() {
    try {
        constexpr std::size_t count = 32 * 1024 * 1024;
        constexpr std::size_t bytes = count * sizeof(float);
        constexpr int repeats = 20;
        constexpr unsigned threads = 256;
        const unsigned blocks = static_cast<unsigned>((count + threads - 1) / threads);
        cudaDeviceProp device{};
        check(cudaGetDeviceProperties(&device, 0));
        ensure_vram_headroom(bytes);
        DeviceBuffer input(bytes), output(bytes);
        std::vector<float> host = make_initial_host_data(count);
        check(cudaMemcpy(input.data, host.data(), bytes, cudaMemcpyHostToDevice));
        Event start, stop;
        std::vector<float> samples[2];
        for (int round = 0; round < 7; ++round) {
            // Alternate order to reduce systematic clock/temperature bias.
            for (int order = 0; order < 2; ++order) {
                const int layout = (round + order) % 2;
                const unsigned stride = layout == 0 ? 1 : 32;
                samples[layout].push_back(
                    benchmark_single_layout(input, output, host, count, blocks, threads, stride, repeats, start, stop)
                );
            }
        }
        print_json_report(device, count, bytes, threads, repeats, samples);
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
