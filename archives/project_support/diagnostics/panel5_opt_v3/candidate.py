"""Experimental ABI wrapper. Loading native libraries is restricted to ECE."""
import ctypes as ct
import support as s


class Candidate:
    def __init__(self, path, digest, expected_variants=29):
        s.target_check()
        s.require(s.sha(path) == digest, 'Candidate binary identity mismatch.')
        self.lib = ct.CDLL(str(path))
        pointer = ct.POINTER(ct.c_float)
        self.lib.p5_create.argtypes = [ct.c_int] * 3 + [pointer, pointer]
        self.lib.p5_create.restype = ct.c_void_p
        self.lib.p5_destroy.argtypes = [ct.c_void_p]
        self.lib.p5_packed_weight_bytes.argtypes = [ct.c_void_p]
        self.lib.p5_packed_weight_bytes.restype = ct.c_size_t
        self.lib.p5_run.argtypes = [ct.c_void_p, pointer, pointer, ct.c_int]
        self.lib.p5_run.restype = ct.c_int
        if expected_variants == 29:
            self.lib.p5_workspace_bytes.argtypes = [ct.c_void_p]
            self.lib.p5_workspace_bytes.restype = ct.c_size_t
        s.require(self.lib.p5_variant_count() == expected_variants, 'Candidate variant count mismatch.')

    def context(self, x, w, bias):
        from common import ptr
        handle = self.lib.p5_create(x.shape[1], x.size // x.shape[1], w.shape[0], ptr(w), ptr(bias))
        s.require(handle, 'Candidate context creation failed.')
        return handle
