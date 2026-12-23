CC ?= cc
CXX ?= c++
NVCC ?= nvcc
PYTHON ?= python3
CFLAGS ?= -O3 -Wall -Wextra -Wpedantic -std=c11
CXXFLAGS ?= -O3 -Wall -Wextra -Wpedantic -std=c++17
GPU_FLAGS ?= -gencode arch=compute_80,code=sm_80 -gencode arch=compute_89,code=sm_89 -gencode arch=compute_120,code=sm_120 -gencode arch=compute_80,code=compute_80

.PHONY: all audit check cuda check-cuda
all: build/audit
build:
	mkdir -p $@
build/prefix.o: native/prefix.c native/prefix.h | build
	$(CC) $(CFLAGS) -c $< -o $@
build/audit: native/audit.cpp native/prefix.h build/prefix.o
	$(CXX) $(CXXFLAGS) $< build/prefix.o -o $@
build/driver.o: native/audit.cpp native/prefix.h | build
	$(CXX) $(CXXFLAGS) -DATLAS_CUDA -c $< -o $@
build/audit-cuda: native/neighbors.cu native/prefix.h build/driver.o build/prefix.o
	$(NVCC) $(NVCCFLAGS) -O3 -std=c++17 $(GPU_FLAGS) $< build/driver.o build/prefix.o -o $@
cuda: build/audit-cuda
audit: all
	$(PYTHON) reuse.py --backend cpu
check: all
	$(PYTHON) -m unittest -v
	$(PYTHON) reuse.py --backend cpu --check
check-cuda: cuda
	$(PYTHON) reuse.py --backend cuda --check

.PHONY: check-go check-web verify benchmark
check-go: | build
	cd tools/cachetrace && go test ./...
	cd tools/cachetrace && go run . > ../../build/cachetrace.csv
	diff -u data/cachetrace.csv build/cachetrace.csv

check-web:
	node --test web/model.test.js

verify: check check-go check-web
	$(PYTHON) prefixatlas.py kv > build/kv-estimates.csv
	diff -u kv-estimates.csv build/kv-estimates.csv
	$(PYTHON) -c 'from draw_snapshot import chart, ROOT; import sys; sys.exit(int(chart() != (ROOT/"assets/classroom.svg").read_text()))'

benchmark:
	$(PYTHON) benchmark.py --mode all
