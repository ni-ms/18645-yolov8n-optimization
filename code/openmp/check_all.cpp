// Bitwise check: ParallelConv against sequential p5_run variant 1 on all five
// workloads, with and without bias, every requested thread count, several
// output-channel splits and both output alignments (streaming and cached).
// Each thread count runs every (osplit, block) pair from --osplit x --block
// (0 = planner chooses). Usage:
//   check_all [--threads 1,2,4,7,10,20] [--osplit 1,3,0] [--block 64,16,0]
//             [--allow-fewer-threads]
// Fallback check: each multi-thread plan is also run from inside an active parallel
// region with max-active-levels 1, so OpenMP grants a team of one. With
// --allow-fewer-threads (e.g. under OMP_THREAD_LIMIT=3), the main loop also accepts
// 1 <= actual <= expect so partial teams (1 < actual < plan.team) are verified.
#include "pointwise_omp.h"
#include "../optimized/candidate.h"
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <random>
#include <stdexcept>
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

static bool check_api_validation() {
    if (!pointwise::ParallelConv::supported(256, 400, 256) ||
        pointwise::ParallelConv::supported(128, 400, 128)) {
        std::fprintf(stderr, "FAIL supported() check\n");
        return false;
    }
    const std::vector<float> dummy(256 * 256, 0.f);
    auto expect_throw = [](auto&& fn, const char* label) {
        try {
            fn();
        } catch (const std::invalid_argument&) {
            return true;
        }
        std::fprintf(stderr, "FAIL constructor did not throw on %s\n", label);
        return false;
    };
    if (!expect_throw([&] { pointwise::ParallelConv(128, 400, 128, dummy.data(), nullptr, 4); }, "unsupported shape"))
        return false;
    if (!expect_throw([&] { pointwise::ParallelConv(256, 400, 256, nullptr, nullptr, 4); }, "null weights"))
        return false;
    if (!expect_throw([&] { pointwise::ParallelConv(256, 400, 256, dummy.data(), nullptr, 0); }, "max_threads=0"))
        return false;
    if (!expect_throw([&] {
            pointwise::ParallelConv(256, 400, 256, dummy.data(), nullptr,
                                    pointwise::ParallelConv::max_supported_threads + 1);
        }, "max_threads overflow"))
        return false;
    return true;
}

int main(int argc, char** argv) {
    std::vector<int> threads{1, 2, 4, 7, 10, 20}, osplits{1, 3, 0}, blocks{64, 16, 0};
    bool allow_fewer = false;
    for (int i = 1; i < argc; ++i) {
        if (!std::strcmp(argv[i], "--allow-fewer-threads")) {
            allow_fewer = true;
        } else if (i + 1 < argc) {
            if (!std::strcmp(argv[i], "--threads")) threads = parse_list(argv[++i]);
            else if (!std::strcmp(argv[i], "--osplit")) osplits = parse_list(argv[++i]);
            else if (!std::strcmp(argv[i], "--block")) blocks = parse_list(argv[++i]);
        }
    }
    if (!check_api_validation()) return 1;
    int max_threads = 1;
    for (int t : threads) max_threads = std::max(max_threads, t);
    const int shapes[5][3] = {{256, 400, 256}, {192, 1600, 64}, {512, 400, 256}, {80, 400, 80}, {384, 100, 256}};
    constexpr float sentinel = 99999.f;
    std::mt19937 random(42);
    std::uniform_real_distribution<float> value(-1.f, 1.f);
    auto fill = [&](std::vector<float>& v) { for (float& x : v) x = value(random); };
    long checks = 0, fallback_checks = 0, partial_checks = 0;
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
            // Negative-input & overlap validation.
            std::vector<float> shared(std::max(nx, ny) + 4, 0.f);
            if (par.run(x.data(), x.data(), 1) != 0 ||
                par.run(shared.data(), shared.data() + 1, 1) != 0 ||
                par.run(shared.data() + 1, shared.data(), 1) != 0 ||
                par.run(nullptr, aligned, 1) != 0 ||
                par.run(x.data(), nullptr, 1) != 0 ||
                par.run(x.data(), aligned, 0) != 0 ||
                par.run(x.data(), aligned, max_threads + 1) != 0 ||
                par.run(x.data(), aligned, 1, -1, 0) != 0 ||
                par.run(x.data(), aligned, 1, 0, 32) != 0 ||
                par.run(x.data(), aligned, pointwise::ParallelConv::Plan{}) != 0 ||
                par.plan(0).team != 0 ||
                par.plan(max_threads + 1).team != 0 ||
                par.plan(1, -1, 0).team != 0 ||
                par.plan(1, 0, 32).team != 0) {
                std::fprintf(stderr, "FAIL invalid-argument rejection C%d/S%d/O%d\n", C, S, O);
                return 1;
            }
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
                        const bool team_ok = allow_fewer ? (actual >= 1 && actual <= expect) : (actual == expect);
                        if (actual > 1 && actual < expect) ++partial_checks;
                        bool ok = team_ok && !std::memcmp(y, ref.data(), ny * sizeof(float)) &&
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
                for (int os : {0, 3})
                  for (int bl : blocks)
                    for (int offset : {0, 1}) {
                        const pointwise::ParallelConv::Plan plan = par.plan(t, os, bl);
                        if (plan.team < 2) continue;
                        fill(x);
                        if (p5_run(seq.get(), x.data(), ref.data(), 1)) return 1;
                        std::fill(storage.begin(), storage.end(), sentinel);
                        float* y = aligned + offset;
                        int actual = -1;
                        #pragma omp parallel num_threads(2)
                        {
                            #pragma omp single
                            actual = par.run(x.data(), y, plan);
                        }
                        const bool ok = actual == 1 && !std::memcmp(y, ref.data(), ny * sizeof(float)) &&
                                        y[ny] == sentinel && (offset == 0 || aligned[0] == sentinel);
                        if (!ok) {
                            std::fprintf(stderr,
                                         "FAIL fallback C%d/S%d/O%d bias=%d threads=%d osplit=%d block=%d offset=%d team=%d actual=%d\n",
                                         C, S, O, use_bias, t, os, bl, offset, plan.team, actual);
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
    std::printf("; aligned/offset output; with/without bias%s)\n", allow_fewer ? "; allow-fewer-threads" : "");
    if (allow_fewer) {
        if (partial_checks == 0) {
            std::fprintf(stderr, "FAIL --allow-fewer-threads: no partial team (1 < actual < planned) occurred\n");
            return 1;
        }
        std::printf("PASS: %ld comparisons ran on a partial team (1 < actual < planned)\n", partial_checks);
    }
    std::printf("PASS: %ld fallback comparisons with fewer granted threads than planned (team of one)\n",
                fallback_checks);
}
