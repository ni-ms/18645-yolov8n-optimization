// layout.h - the one activation layout of the team design (report Sec. IV-B):
//
//   [C/8][H+2][W+2][8]
//
// 8 channels of one pixel are one aligned 32-byte load, a tile reads
// consecutive pixels, and the ring of zeros around every 8-channel plane is
// the 3x3 padding. A concatenation is one tensor; each producer writes into a
// view of its channel range (views allocate nothing).
#pragma once
#include <cstddef>
#include <cstdlib>
#include <cstring>
#include <cassert>

struct Tensor {
    float* d = nullptr;   // padded origin (row -1, column -1) of channel block 0
    int C = 0, H = 0, W = 0;
    ptrdiff_t rs = 0;     // floats per padded row:     (W+2)*8
    ptrdiff_t bs = 0;     // floats per 8-channel plane: (H+2)*(W+2)*8
    int nblk() const { return (C + 7) / 8; }
    // Interior pixel (y, x) of block b; y and x may be -1 or H / W (the ring).
    float* px(int b, int y, int x) const { return d + b * bs + (y + 1) * rs + (x + 1) * 8; }
};

static inline void* tk_aligned_alloc(size_t bytes) {
    void* p = nullptr;
    size_t n = (bytes + 63) / 64 * 64;
    if (posix_memalign(&p, 64, n ? n : 64) != 0) return nullptr;
    std::memset(p, 0, n ? n : 64);
    return p;
}

// Zero-filled, so the ring is zero.
static inline Tensor tensor_alloc(int C, int H, int W) {
    Tensor t;
    t.C = C; t.H = H; t.W = W;
    t.rs = (ptrdiff_t)(W + 2) * 8;
    t.bs = (ptrdiff_t)(H + 2) * t.rs;
    t.d = (float*)tk_aligned_alloc(sizeof(float) * (size_t)t.nblk() * t.bs);
    return t;
}
static inline void tensor_free(Tensor& t) { std::free(t.d); t.d = nullptr; }

// Channels [c0, c0+C) of t; c0 must be a multiple of 8.
static inline Tensor tensor_view(const Tensor& t, int c0, int C) {
    assert(c0 % 8 == 0 && c0 + C <= t.nblk() * 8);
    Tensor v = t;
    v.d = t.d + (ptrdiff_t)(c0 / 8) * t.bs;
    v.C = C;
    return v;
}

// NCHW (dense, C*H*W) <-> blocked layout. Channels past C in the last block are 0.
static inline void tensor_from_nchw(Tensor& t, const float* src) {
    for (int c = 0; c < t.C; ++c)
        for (int y = 0; y < t.H; ++y)
            for (int x = 0; x < t.W; ++x)
                t.px(c / 8, y, x)[c % 8] = src[((size_t)c * t.H + y) * t.W + x];
}
static inline void tensor_to_nchw(const Tensor& t, float* dst) {
    for (int c = 0; c < t.C; ++c)
        for (int y = 0; y < t.H; ++y)
            for (int x = 0; x < t.W; ++x)
                dst[((size_t)c * t.H + y) * t.W + x] = t.px(c / 8, y, x)[c % 8];
}
