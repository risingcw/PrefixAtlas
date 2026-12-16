# Contributing to PrefixAtlas

A useful contribution can be as small as a counterexample. If two implementations disagree, include the smallest synthetic case that shows the difference.

## Choose a check

| Area | Command | Expected result |
| --- | --- | --- |
| Python and native code | `make check` | Unit tests pass and the sorted-row audit matches the trie |
| Go | `make check-go` | The LRU trace matches the published CSV |
| JavaScript | `make check-web` | The two models agree with Python and Go fixtures |
| CUDA | `make check-cuda` | The device and C agree on every adjacent pair |
| Documentation | `python3 draw_snapshot.py` | A regenerated chart matches its CSV |

Install `requirements.txt` in a virtual environment for the Python tests. Use `make verify` for the full CPU suite, with C11, C++17, Go 1.21+ and Node 20+ available. GPU-specific changes should state the architecture, toolkit and driver used, and whether the kernel actually ran.

## Submit a reproduction

1. Record the repository commit, checkpoint revision and engine version. Keep the request digest and both cache arms.
2. Give the GPU model, VRAM, anonymous host slot, hourly rate and tested profile. Include failure counts, timeouts and any manual exclusions.
3. Use synthetic input. Remove account information, IP addresses, private prompts, credentials, rental URLs and server logs.
4. Attach a small CSV or a public link you control. Keep generated run folders outside the commit.

Changes to workload generation should explain how existing digests and result comparability are affected. Update the fixtures and the relevant test in the same pull request. For a documentation fix, check that links work from the rendered file.
