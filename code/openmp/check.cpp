#include "primary.h"
#include "../optimized/candidate.h"
#include <algorithm>
#include <array>
#include <cstdio>
#include <cstring>
#include <memory>
#include <random>
#include <vector>

int main() {
    constexpr int c = 256, s = 400, o = 256;
    std::vector<float> weights(c * o), bias(o), input(c * s), reference(o * s);
    alignas(64) static std::array<float, o * s + 3> storage;
    std::mt19937 random(42);
    std::uniform_real_distribution<float> value(-1.f, 1.f);
    auto fill = [&](auto& v) { for (float& x : v) x = value(random); };
    fill(weights);
    fill(bias);
    for (bool use_bias : {false, true}) {
        const float* b = use_bias ? bias.data() : nullptr;
        pointwise::PrimaryOpenMP parallel(weights.data(), b);
        std::unique_ptr<void, decltype(&p5_destroy)> serial(
            p5_create(c, s, o, weights.data(), b), p5_destroy);
        if (!serial || parallel.run(input.data(), input.data(), 2) != 0) return 1;
        for (int threads : {1, 2, 4}) {
            for (int offset : {0, 1}) {
                fill(input);
                if (p5_run(serial.get(), input.data(), reference.data(), 1)) return 1;
                storage.fill(99999.f);
                float* output = storage.data() + offset;
                int actual = parallel.run(input.data(), output, threads);
                if (actual != threads || std::memcmp(output, reference.data(), o * s * sizeof(float))
                    || output[o * s] != 99999.f || (offset && storage.front() != 99999.f)) {
                    std::fprintf(stderr, "Failed: requested=%d actual=%d offset=%d bias=%d\n",
                                 threads, actual, offset, use_bias);
                    return 1;
                }
            }
        }
    }
    std::puts("Primary OpenMP matches sequential variant 1 at 1, 2 and 4 threads.");
}
