#include "primary.h"
#include "../optimized/fixed_tiles.h"
#include "../optimized/tuned_tiles.h"
#include "../optimized/pack_tiles.h"
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <omp.h>

namespace pointwise {
namespace {
constexpr int channels = 256, positions = 400, outputs = 256;
constexpr int panel_width = 64, tile_width = 16, group = 6;
constexpr int full_outputs = outputs / group * group;
constexpr int panels = (positions + panel_width - 1) / panel_width;
static_assert(positions % panel_width == tile_width && outputs % group == 4);
}

PrimaryOpenMP::PrimaryOpenMP(const float* weights, const float* bias)
    : packed_weights_(full_outputs * channels), tail_weights_(4 * channels), bias_(outputs) {
    if (!weights) throw std::invalid_argument("missing convolution weights");
    if (bias) std::copy_n(bias, outputs, bias_.begin());
    for (int o = 0; o < full_outputs; o += group)
        for (int k = 0; k < channels; ++k)
            for (int m = 0; m < group; ++m)
                packed_weights_[o * channels + k * group + m] = weights[(o + m) * channels + k];
    std::copy_n(weights + full_outputs * channels, tail_weights_.size(), tail_weights_.begin());
}

template<bool Stream>
void PrimaryOpenMP::panel(const float* x, float* y, float* packed, int start) const {
    const int width = std::min(panel_width, positions - start);
    if (width == panel_width) pack_block_major<panel_width>(x + start, packed);
    else pack_block_major<tile_width>(x + start, packed);

    for (int s = 0; s < width; s += tile_width) {
        const float* block = packed + s * channels;
        float* out = y + start + s;
        for (int o = 0; o < full_outputs; o += group)
            fixed_tile<group,true,4,channels,tile_width,positions,false,true,Stream>(
                block, packed_weights_.data() + o * channels, bias_.data() + o,
                out + o * positions, 0, channels);
        fresh_tile<4,2,false,true>(block, tail_weights_.data(), bias_.data() + full_outputs,
            out + full_outputs * positions, channels, tile_width, positions, 0, channels);
    }
}

int PrimaryOpenMP::run(const float* x, float* y, int threads) const {
    if (!x || !y || threads < 1) return 0;
    const auto src = reinterpret_cast<std::uintptr_t>(x);
    const auto dst = reinterpret_cast<std::uintptr_t>(y);
    if (std::max(src, dst) - std::min(src, dst) < channels * positions * sizeof(float))
        return 0;
    const bool streaming = dst % 64 == 0;
    int actual = 0;
    const int workers = std::min(threads, panels);
    #pragma omp parallel num_threads(workers)
    {
        alignas(64) float packed[channels * panel_width];
        #pragma omp master
        actual = omp_get_num_threads();
        #pragma omp for schedule(static) nowait
        for (int p = 0; p < panels; ++p) {
            if (streaming) panel<true>(x, y, packed, p * panel_width);
            else panel<false>(x, y, packed, p * panel_width);
        }
        // Each issuing thread orders its own streaming stores before joining.
        if (streaming) _mm_sfence();
    }
    return actual;
}
}
