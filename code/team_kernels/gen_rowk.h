// gen_rowk.h - C interface of the generated 1x1 row kernels (gen_rowk.py).
// Available when built with -DTK_GEN and linked with the generated rowk_gen.S
// (ece006 only). Full tiles only; every 8-channel block is complete.
#pragma once
extern "C" {
struct GenRowArgs {
    const float* in;     // input of block 0, output pixel 0 of the first tile
    const float* w;      // packed weights [nb][8][16]
    float* out0;         // channels 0-7 of the group, first tile
    float* out1;         // channels 8-15
    const float* init0;  // bias (bias kernels)
    const float* init1;
    long nb;             // blocks
    long in_bs_bytes;    // input block stride in bytes
    long ntiles;         // tiles in the row (>= 1)
};
typedef void (*GenRowFn)(const GenRowArgs*);
// schedule variants v = 0 .. tk_gen_nvar_<NW>-1; descriptions in tk_gen_desc_<NW>
extern GenRowFn const tk_gen_rowk1_5_bias[], tk_gen_rowk1_5_acc[];
extern GenRowFn const tk_gen_rowk1_6_bias[], tk_gen_rowk1_6_acc[];
extern const long tk_gen_nvar_5, tk_gen_nvar_6;
extern const char* const tk_gen_desc_5[];
extern const char* const tk_gen_desc_6[];
}
