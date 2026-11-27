#pragma once
#include <vector>

namespace pointwise {
// FP32 NCHW Conv+bias for the retained C256/S400/O256 workload.
// Constructor copies O-by-C weights and optional O-element bias.
class PrimaryOpenMP {
public:
    PrimaryOpenMP(const float* weights, const float* bias);
    // x and y each hold 256*400 floats and must not overlap.
    // Returns the actual OpenMP team size, or zero on invalid arguments.
    int run(const float* x, float* y, int threads) const;

private:
    template<bool Stream>
    void panel(const float* x, float* y, float* packed, int start) const;
    std::vector<float> packed_weights_, tail_weights_, bias_;
};
}
