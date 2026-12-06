// Bitwise check: ParallelConv against sequential p5_run variant 1 on all five
// workloads, with and without bias, every requested thread count, several
// output-channel splits and both output alignments (streaming and cached).
// Each thread count runs every (osplit, block) pair from --osplit x --block
// (0 = planner chooses). Usage: check_all [--threads 1,2,4,7,10,20] [--osplit 1,3,0] [--block 64,16,0]
// Fallback check: each multi-thread plan is also run from inside an active parallel
// region with max-active-levels 1, so OpenMP grants a team of one. The output must
// still match sequential bit for bit (every planned range covered).
#include "pointwise_omp.h"
#include "../optimized/candidate.h"
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <random>
#include <string>
#include <vector>
#include <omp.h>

static std::vector<int> parse_list(const char* s) {
    std::vector<int> v;
    for (const char* p = s; *p;) {
        char* end;
        v.push_back((int)std::strtol(p, &end, 10));
        p = *end ? end + 1 : end;
    }
    return v;
}

int main(int argc, char** argv) {
    std::vector<int> threads{1, 2, 4, 7, 10, 20}, osplits{1, 3, 0}, blocks{64, 16, 0};
    for (int i = 1; i + 1 < argc; i += 2) {
        if (!std::strcmp(argv[i], "--threads")) threads = parse_list(argv[i + 1]);
        else if (!std::strcmp(argv[i], "--osplit")) osplits = parse_list(argv[i + 1]);
        else if (!std::strcmp(argv[i], "--block")) blocks = parse_list(argv[i + 1]);
    }
    int max_threads = 1;
    for (int t : threads) max_threads = std::max(max_threads, t);
    const int shapes[5][3] = {{256, 400, 256}, {192, 1600, 64}, {512, 400, 256}, {80, 400, 80}, {384, 100, 256}};
    constexpr float sentinel = 99999.f;
    std::mt19937 random(42);
    std::uniform_real_distribution<float> value(-1.f, 1.f);
    auto fill = [&](std::vector<float>& v) { for (float& x : v) x = value(random); };
    long checks = 0, fallback_checks = 0;
    for (auto& sh : shapes) {
        const int C = sh[0], S = sh[1], O = sh[2];
        const size_t nx = (size_t)C * S, ny = (size_t)O * S;
        std::vector<float> w((size_t)O * C), bias(O), x(nx), ref(ny);
        // 64-byte aligned storage with room for a +1 float offset and a trailing sentinel.
        std::vector<float> storage(ny + 32);
        float* aligned = reinterpret_cast<float*>((reinterpret_cast<uintptr_t>(storage.data()) + 63) & ~uintptr_t(63));
        fill(w);
        fill(bias);
        for (bool use_bias : {false, true}) {
            const float* b = use_bias ? bias.data() : nullptr;
            pointwise::ParallelConv par(C, S, O, w.data(), b, max_threads);
            std::unique_ptr<void, decltype(&p5_destroy)> seq(p5_create(C, S, O, w.data(), b), p5_destroy);
            if (!seq) { std::fprintf(stderr, "p5_create failed\n"); return 1; }
            if (par.run(x.data(), x.data(), 1) != 0) { std::fprintf(stderr, "overlap not rejected\n"); return 1; }
            for (int t : threads)
                for (int os : osplits)
                  for (int bl : blocks)
                    for (int offset : {0, 1}) {
                        fill(x);
                        if (p5_run(seq.get(), x.data(), ref.data(), 1)) return 1;
                        std::fill(storage.begin(), storage.end(), sentinel);
                        float* y = aligned + offset;
                        const int expect = par.plan(t, os, bl).team;
                        const int actual = par.run(x.data(), y, t, os, bl);
                        bool ok = actual == expect && !std::memcmp(y, ref.data(), ny * sizeof(float)) &&
                                  y[ny] == sentinel && (offset == 0 || aligned[0] == sentinel);
                        if (!ok) {
                            size_t bad = 0;
                            while (bad < ny && !std::memcmp(y + bad, ref.data() + bad, sizeof(float))) ++bad;
                            std::fprintf(stderr,
                                         "FAIL C%d/S%d/O%d bias=%d threads=%d osplit=%d block=%d offset=%d actual=%d expect=%d "
                                         "first_mismatch=%zu\n", C, S, O, use_bias, t, os, bl, offset, actual, expect, bad);
                            return 1;
                        }
                        ++checks;
                    }
            // Fewer granted threads than planned: nested region => team of one.
            const int saved_levels = omp_get_max_active_levels();
            omp_set_max_active_levels(1);
            for (int t : threads)
                for (int bl : blocks) {
                    const pointwise::ParallelConv::Plan plan = par.plan(t, 0, bl);
                    if (plan.team < 2) continue;
                    fill(x);
                    if (p5_run(seq.get(), x.data(), ref.data(), 1)) return 1;
                    std::fill(storage.begin(), storage.end(), sentinel);
                    int actual = -1;
                    #pragma omp parallel num_threads(2)
                    {
                        #pragma omp single
                        actual = par.run(x.data(), aligned, plan);
                    }
                    const bool ok = actual == 1 && !std::memcmp(aligned, ref.data(), ny * sizeof(float)) &&
                                    aligned[ny] == sentinel;
                    if (!ok) {
                        std::fprintf(stderr, "FAIL fallback C%d/S%d/O%d bias=%d threads=%d block=%d team=%d actual=%d\n",
                                     C, S, O, use_bias, t, bl, plan.team, actual);
                        return 1;
                    }
                    ++fallback_checks;
                }
            omp_set_max_active_levels(saved_levels);
        }
        std::printf("PASS C%d/S%d/O%d\n", C, S, O);
    }
    std::printf("PASS: %ld bitwise comparisons with sequential variant 1 (threads", checks);
    for (int t : threads) std::printf(" %d", t);
    std::printf("; osplit");
    for (int o : osplits) std::printf(" %d", o);
    std::printf("; block");
    for (int b : blocks) std::printf(" %d", b);
    std::printf("; aligned/offset output; with/without bias)\n");
    std::printf("PASS: %ld fallback comparisons with fewer granted threads than planned (team of one)\n",
                fallback_checks);
}
