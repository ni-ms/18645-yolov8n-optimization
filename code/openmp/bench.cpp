// Complete-call timing of sequential p5_run variant 1 and ParallelConv on the
// five workloads. The timed call includes packing, compute, stores and the
// OpenMP join; weight packing/allocation happens once before timing.
// Each (shape, threads, config) runs warmups, calibrates a batch of >= --min-ms,
// then records --repeats batches. After timing, the output is compared bitwise
// with sequential variant 1.
//
// Order of measurements (one process):
//   1. the sequential baseline of every workload, before any OpenMP team exists;
//   2. thread counts in ascending order, each over all workloads and configs.
// Runs before 5 December 2026 looped over workloads first. Their sequential and
// 1-thread cells for the four workloads timed after C256's 20-thread cells were
// 1.26-1.31x slower than the same code timed elsewhere (status.md Step 150).
// This order times every sequential and 1-thread cell before any worker thread
// is created, and a thread count never follows a larger one.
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

static float* align64(std::vector<float>& v) {
    return reinterpret_cast<float*>((reinterpret_cast<uintptr_t>(v.data()) + 63) & ~uintptr_t(63));
}

// One workload: inputs, the sequential reference output and both implementations.
struct Workload {
    int C, S, O;
    double flop;
    std::vector<float> w, b, xs, ys, rs;
    float *x, *y, *ref;
    std::unique_ptr<void, decltype(&p5_destroy)> seq{nullptr, p5_destroy};
    std::unique_ptr<pointwise::ParallelConv> par;
    double seq_median = 0;
};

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
    threads.erase(std::remove_if(threads.begin(), threads.end(), [](int t) { return t < 1; }), threads.end());
    std::sort(threads.begin(), threads.end());
    threads.erase(std::unique(threads.begin(), threads.end()), threads.end());
    const int max_threads = threads.empty() ? 1 : threads.back();
    FILE* out = std::fopen(out_path.c_str(), "a");
    if (!out) { std::perror(out_path.c_str()); return 1; }
    std::fseek(out, 0, SEEK_END);
    if (std::ftell(out) == 0)
        std::fprintf(out, "impl,label,config,C,S,O,threads,actual_threads,osplit,block,items,repeat,ns_per_call,gflops,"
                          "flop_per_nominal_core_cycle,cpus\n");
    auto row = [&](const Workload& u, const char* impl, const char* config, int t, int actual, int os, int block,
                   int items, int r, double ns, const std::string& cpus) {
        const double gf = u.flop / ns;  // FLOP per ns == GFLOP/s
        std::fprintf(out, "%s,%s,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%.1f,%.3f,%.4f,%s\n", impl, label.c_str(), config, u.C,
                     u.S, u.O, t, actual, os, block, items, r, ns, gf, u.flop / (ns * 2.4 * actual), cpus.c_str());
    };

    // Inputs use the same generator stream, in the same order, as earlier runs.
    const int shapes[5][3] = {{256, 400, 256}, {192, 1600, 64}, {512, 400, 256}, {80, 400, 80}, {384, 100, 256}};
    std::mt19937 random(7);
    std::uniform_real_distribution<float> value(-1.f, 1.f);
    std::vector<std::unique_ptr<Workload>> work;
    for (auto& sh : shapes) {
        auto u = std::make_unique<Workload>();
        u->C = sh[0], u->S = sh[1], u->O = sh[2];
        const size_t nx = (size_t)u->C * u->S, ny = (size_t)u->O * u->S;
        u->flop = 2.0 * u->C * u->S * u->O;
        u->w.resize((size_t)u->O * u->C), u->b.resize(u->O);
        u->xs.resize(nx + 16), u->ys.resize(ny + 16), u->rs.resize(ny + 16);
        u->x = align64(u->xs), u->y = align64(u->ys), u->ref = align64(u->rs);
        for (float& v : u->w) v = value(random);
        for (float& v : u->b) v = value(random);
        for (size_t i = 0; i < nx; ++i) u->x[i] = value(random);
        u->seq.reset(p5_create(u->C, u->S, u->O, u->w.data(), u->b.data()));
        u->par = std::make_unique<pointwise::ParallelConv>(u->C, u->S, u->O, u->w.data(), u->b.data(), max_threads);
        work.push_back(std::move(u));
    }

    // 1. Sequential reference (single thread, caller's CPU), before any OpenMP team.
    for (auto& u : work) {
        auto seq_times = measure([&] { p5_run(u->seq.get(), u->x, u->ref, 1); }, repeats, min_ms);
        const std::string seq_cpu = std::to_string(sched_getcpu());
        for (int r = 0; r < repeats; ++r) row(*u, "sequential", "sequential", 1, 1, 0, 64, 1, r, seq_times[r], seq_cpu);
        std::sort(seq_times.begin(), seq_times.end());
        u->seq_median = seq_times[repeats / 2];
        std::printf("C%d/S%d/O%d sequential median %.1f us\n", u->C, u->S, u->O, u->seq_median / 1e3);
    }
    std::fflush(out);

    // 2. Configurations: name, osplit, block (0 = planner chooses), by ascending thread count.
    struct Config { const char* name; int osplit, block; };
    const Config configs[] = {{"panel64", 1, 64}, {"auto", 0, 0}, {"auto64", 0, 64}, {"auto16", 0, 16}};
    for (int t : threads) {
        for (auto& u : work)
            for (const Config& cfg : configs) {
                if (!selected(cfg.name)) continue;
                const auto plan = u->par->plan(t, cfg.osplit, cfg.block);
                std::fill(u->y, u->y + (size_t)u->O * u->S, 99999.f);
                int actual = 0;
                auto times = measure([&] { actual = u->par->run(u->x, u->y, plan); }, repeats, min_ms);
                if (std::memcmp(u->y, u->ref, (size_t)u->O * u->S * sizeof(float))) {
                    std::fprintf(stderr, "FAIL output mismatch C%d threads=%d config=%s\n", u->C, t, cfg.name);
                    return 1;
                }
                const std::string cpus = cpus_of_team(actual);
                for (int r = 0; r < repeats; ++r)
                    row(*u, "openmp", cfg.name, t, actual, plan.osplit, plan.block, plan.items, r, times[r], cpus);
                std::sort(times.begin(), times.end());
                const double med = times[repeats / 2];
                std::printf("C%d/S%d/O%d threads=%2d %-7s (actual %2d) block=%2d osplit=%2d items=%4d median %8.1f us  "
                            "%.1f GFLOP/s  speedup %.2fx  cpus [%s]\n", u->C, u->S, u->O, t, cfg.name, actual,
                            plan.block, plan.osplit, plan.items, med / 1e3, u->flop / med, u->seq_median / med,
                            cpus.c_str());
            }
        std::fflush(out);
    }
    std::fclose(out);
}
