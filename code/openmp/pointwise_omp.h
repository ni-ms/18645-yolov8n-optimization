#pragma once
#include <array>
#include <vector>

namespace pointwise {
// OpenMP FP32 NCHW 1x1 Conv+bias for the five measured YOLOv8n workloads:
// C256/S400/O256, C192/S1600/O64, C512/S400/O256, C80/S400/O80, C384/S100/O256.
//
// Work item = (spatial block of `block` positions, contiguous range of
// output-channel groups). Each item computes its outputs with the same tile
// templates, packing layout and ascending-k reduction order as sequential
// p5_run variant 1, so results are bitwise identical for any plan.
//
// Planning: items are ordered block-major and split into contiguous,
// cost-balanced ranges, one per thread. Cost = useful FLOP + packing (charged
// once per distinct block a thread touches) + a per-item overhead. With
// block = 0 and/or osplit = 0 the planner searches block in {64, 16} and every
// output split and keeps the plan with the smallest modelled makespan. Auto
// plans are precomputed in the constructor; run() never allocates.
class ParallelConv {
public:
    static constexpr int max_supported_threads = 256;
    struct Plan {
        int block = 64, osplit = 1, items = 0, team = 0;
        double makespan = 0;
        std::array<int, max_supported_threads + 1> start{};  // thread t runs [start[t], start[t+1])
    };

    ParallelConv(int C, int S, int O, const float* weights, const float* bias, int max_threads);
    static bool supported(int C, int S, int O);

    // block: 64 or 16 spatial positions per item, 0 = auto.
    // osplit: output-channel chunks per block, 0 = auto.
    // Returns the actual OpenMP team size, or 0 on invalid arguments. If OpenMP grants
    // fewer threads than planned, the granted threads cover every planned range, so
    // the output is still complete and bitwise identical; only the speed changes.
    int run(const float* x, float* y, int threads, int osplit = 0, int block = 0) const;
    Plan plan(int threads, int osplit = 0, int block = 0) const;
    // Runs a plan from plan() (no planning cost inside the timed call).
    int run(const float* x, float* y, const Plan& p) const;

private:
    Plan make_plan(int threads, int osplit, int block) const;
    float* scratch(int thread) const;
    int C_, S_, O_, M_, max_threads_, groups_;
    std::vector<float> w_, b_, wp5_, wp6_, wp8_;
    std::vector<Plan> auto_plans_;
    mutable std::vector<float> scratch_;
    size_t scratch_stride_;
};
}
