#pragma once
#include <vector>

namespace pointwise {
// OpenMP FP32 NCHW 1x1 Conv+bias for the five measured YOLOv8n workloads:
// C256/S400/O256, C192/S1600/O64, C512/S400/O256, C80/S400/O80, C384/S100/O256.
//
// Work item = (64-position spatial panel, contiguous range of output-channel
// groups). Each item computes every output in its range with the same tile
// templates, packing layout and ascending-k reduction order as sequential
// p5_run variant 1, so results are bitwise identical for any thread count.
// A thread that runs consecutive items of one panel packs that panel once.
class ParallelConv {
public:
    // Copies O-by-C weights and optional O-element bias. max_threads sizes the
    // per-thread packing scratch; run() never allocates.
    ParallelConv(int C, int S, int O, const float* weights, const float* bias, int max_threads);
    static bool supported(int C, int S, int O);

    // osplit = output-channel chunks per panel; 0 picks enough chunks to give
    // every requested thread at least one item. Returns the actual team size,
    // or 0 on invalid arguments (overlap, threads out of range).
    int run(const float* x, float* y, int threads, int osplit = 0) const;
    int items(int threads, int osplit) const;

    int C() const { return C_; }
    int S() const { return S_; }
    int O() const { return O_; }

private:
    int chunks(int threads, int osplit) const;
    float* scratch(int thread) const;
    int C_, S_, O_, M_, max_threads_, panels_, groups_;
    std::vector<float> w_, b_, wp5_, wp6_, wp8_;
    mutable std::vector<float> scratch_;
    size_t scratch_stride_;
};
}
