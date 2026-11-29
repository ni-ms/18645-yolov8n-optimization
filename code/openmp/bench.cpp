// Complete-call timing of sequential p5_run variant 1 and ParallelConv on the
// five workloads. The timed call includes packing, compute, stores and the
// OpenMP join; weight packing/allocation happens once before timing.
// Each (shape, threads, config) runs warmups, calibrates a batch of >= --min-ms,
// then records --repeats batches. After timing, the output is compared bitwise
// with sequential variant 1.
//
// Usage: bench [--threads 1,2,4,7,10,20] [--repeats 7]
//              [--min-ms 50] [--label close] [--out results.csv]
//              [--configs panel64,auto,auto64,auto16]
#include "pointwise_omp.h"
#include "../optimized/candidate.h"
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <random>
#include <sched.h>
#include <string>
#include <vector>
#include <omp.h>

using Clock = std::chrono::steady_clock;

static std::vector<int> parse_list(const char* s) {
    std::vector<int> v;
    for (const char* p = s; *p;) {
        char* end;
        v.push_back((int)std::strtol(p, &end, 10));
        p = *end ? end + 1 : end;
    }
    return v;
}

static std::string cpus_of_team(int threads) {
    std::vector<int> cpu(threads, -1);
    #pragma omp parallel num_threads(threads)
    cpu[omp_get_thread_num()] = sched_getcpu();
    std::string s;
    for (int c : cpu) s += (s.empty() ? "" : " ") + std::to_string(c);
    return s;
}

template<class F>
static double ns_per_call(F&& call, long n) {
    const auto t0 = Clock::now();
    for (long i = 0; i < n; ++i) call();
    return std::chrono::duration<double, std::nano>(Clock::now() - t0).count() / n;
}

template<class F>
static std::vector<double> measure(F&& call, int repeats, double min_ms) {
    for (int i = 0; i < 10; ++i) call();
    long n = 1;
    while (ns_per_call(call, n) * n < min_ms * 1e6) n *= 2;
    std::vector<double> out;
    for (int r = 0; r < repeats; ++r) out.push_back(ns_per_call(call, n));
    return out;
}

int main(int argc, char** argv) {
    std::vector<int> threads{1, 2, 4, 7, 10, 20};
    std::string config_list = "panel64,auto,auto64,auto16";
    int repeats = 7;
    double min_ms = 50;
    std::string label = "default", out_path = "bench_ours.csv";
    for (int i = 1; i + 1 < argc; i += 2) {
        const std::string a = argv[i];
        if (a == "--threads") threads = parse_list(argv[i + 1]);
        else if (a == "--configs") config_list = "," + std::string(argv[i + 1]) + ",";
        else if (a == "--repeats") repeats = std::atoi(argv[i + 1]);
        else if (a == "--min-ms") min_ms = std::atof(argv[i + 1]);
        else if (a == "--label") label = argv[i + 1];
        else if (a == "--out") out_path = argv[i + 1];
    }
    if (config_list.front() != ',') config_list = "," + config_list + ",";
    auto selected = [&](const char* name) { return config_list.find("," + std::string(name) + ",") != std::string::npos; };
    int max_threads = 1;
    for (int t : threads) max_threads = std::max(max_threads, t);
    FILE* out = std::fopen(out_path.c_str(), "a");
    if (!out) { std::perror(out_path.c_str()); return 1; }
    std::fseek(out, 0, SEEK_END);
    if (std::ftell(out) == 0)
        std::fprintf(out, "impl,label,config,C,S,O,threads,actual_threads,osplit,block,items,repeat,ns_per_call,gflops,"
                          "flop_per_nominal_core_cycle,cpus\n");

    const int shapes[5][3] = {{256, 400, 256}, {192, 1600, 64}, {512, 400, 256}, {80, 400, 80}, {384, 100, 256}};
    std::mt19937 random(7);
    std::uniform_real_distribution<float> value(-1.f, 1.f);
    for (auto& sh : shapes) {
        const int C = sh[0], S = sh[1], O = sh[2];
        const size_t nx = (size_t)C * S, ny = (size_t)O * S;
        const double flop = 2.0 * C * S * O;
        std::vector<float> w((size_t)O * C), b(O), xs(nx + 16), ys(ny + 16), rs(ny + 16);
        auto align = [](std::vector<float>& v) {
            return reinterpret_cast<float*>((reinterpret_cast<uintptr_t>(v.data()) + 63) & ~uintptr_t(63));
        };
        float *x = align(xs), *y = align(ys), *ref = align(rs);
        for (float& v : w) v = value(random);
        for (float& v : b) v = value(random);
        for (size_t i = 0; i < nx; ++i) x[i] = value(random);
        std::unique_ptr<void, decltype(&p5_destroy)> seq(p5_create(C, S, O, w.data(), b.data()), p5_destroy);
        pointwise::ParallelConv par(C, S, O, w.data(), b.data(), max_threads);
        auto row = [&](const char* impl, const char* config, int t, int actual, int os, int block, int items, int r,
                       double ns, const std::string& cpus) {
            const double gf = flop / ns;  // FLOP per ns == GFLOP/s
            std::fprintf(out, "%s,%s,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%.1f,%.3f,%.4f,%s\n", impl, label.c_str(), config, C,
                         S, O, t, actual, os, block, items, r, ns, gf, flop / (ns * 2.4 * actual), cpus.c_str());
        };

        // Sequential reference (single thread, caller's CPU).
        auto seq_times = measure([&] { p5_run(seq.get(), x, ref, 1); }, repeats, min_ms);
        const std::string seq_cpu = std::to_string(sched_getcpu());
        for (int r = 0; r < repeats; ++r) row("sequential", "sequential", 1, 1, 0, 64, 1, r, seq_times[r], seq_cpu);
        std::sort(seq_times.begin(), seq_times.end());
        std::printf("C%d/S%d/O%d sequential median %.1f us\n", C, S, O, seq_times[repeats / 2] / 1e3);

        // Configurations: name, osplit, block (0 = planner chooses).
        struct Config { const char* name; int osplit, block; };
        const Config configs[] = {{"panel64", 1, 64}, {"auto", 0, 0}, {"auto64", 0, 64}, {"auto16", 0, 16}};
        for (int t : threads)
            for (const Config& cfg : configs) {
                if (!selected(cfg.name)) continue;
                const auto plan = par.plan(t, cfg.osplit, cfg.block);
                int actual = 0;
                auto times = measure([&] { actual = par.run(x, y, plan); }, repeats, min_ms);
                if (std::memcmp(y, ref, ny * sizeof(float))) {
                    std::fprintf(stderr, "FAIL output mismatch C%d threads=%d config=%s\n", C, t, cfg.name);
                    return 1;
                }
                const std::string cpus = cpus_of_team(actual);
                for (int r = 0; r < repeats; ++r)
                    row("openmp", cfg.name, t, actual, plan.osplit, plan.block, plan.items, r, times[r], cpus);
                std::sort(times.begin(), times.end());
                const double med = times[repeats / 2];
                std::printf("  threads=%2d %-7s (actual %2d) block=%2d osplit=%2d items=%4d median %8.1f us  "
                            "%.1f GFLOP/s  speedup %.2fx  cpus [%s]\n", t, cfg.name, actual, plan.block,
                            plan.osplit, plan.items, med / 1e3, flop / med, seq_times[repeats / 2] / med, cpus.c_str());
            }
        std::fflush(out);
    }
    std::fclose(out);
}
