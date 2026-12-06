# Team-design kernels (reconstruction from the 4 December 2026 team report).
# Build and run on ece006 (GCC 8.5, as in the report). Do not run the target
# kernels on the Mac; `make check-logic` there builds the scalar emulation.
CXX      ?= g++
CXXFLAGS ?= -O3 -std=c++17 -Wall -Wextra -Wno-unused-function
ARCH     ?= -mavx2 -mfma -mprfchw
LDFLAGS  ?= -pthread

HDRS = vec8.h layout.h rowk.h silu.h conv.h pool.h

all: test_kernels bench_kernels

test_kernels: test_kernels.cpp $(HDRS)
	$(CXX) $(CXXFLAGS) $(ARCH) $< -o $@ $(LDFLAGS)

bench_kernels: bench_kernels.cpp $(HDRS)
	$(CXX) $(CXXFLAGS) $(ARCH) $< -o $@ $(LDFLAGS)

test: test_kernels
	./test_kernels --full

bench: bench_kernels
	taskset -c 2 ./bench_kernels

# ece006 only: assembly of every kernel (asm_probe.cpp) into ASM_DIR, with a summary.
ASM_DIR ?= asm_out
asm: asm_probe.cpp $(HDRS)
	mkdir -p $(ASM_DIR)
	$(CXX) $(CXXFLAGS) $(ARCH) -S -masm=intel -fverbose-asm asm_probe.cpp -o $(ASM_DIR)/team_kernels.s
	$(CXX) $(CXXFLAGS) $(ARCH) -c asm_probe.cpp -o $(ASM_DIR)/team_kernels.o
	objdump -d -C -M intel --no-show-raw-insn $(ASM_DIR)/team_kernels.o > $(ASM_DIR)/team_kernels.dis
	python3 asm_summary.py $(ASM_DIR)/team_kernels.dis probe_ | tee $(ASM_DIR)/team_kernels_summary.txt

# Non-x86 logic check: scalar emulation, not the target kernel.
check-logic: test_kernels.cpp $(HDRS)
	$(CXX) $(CXXFLAGS) $< -o test_kernels_emulated $(LDFLAGS) && ./test_kernels_emulated

clean:
	rm -rf test_kernels bench_kernels test_kernels_emulated asm_out

.PHONY: all test bench asm check-logic clean
