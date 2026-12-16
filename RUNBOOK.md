# Reproducing a paired run

## Lium

**Before renting.** Run `python3 prefixatlas.py nodes` on the client. This reads the [public nodes feed](https://docs.lium.io/developers/public-nodes-feed) once. Refresh no more than once a minute. Save a copy privately if you want to use `nodes --file snapshot.json`. Empty results mean that no returned offer passed all filters.

Choose a Secure pod exposing exactly one standard 24 GB 4090 or 32 GB 5090. Confirm the selected count, driver compatibility, disk space for model files and the **total** hourly cost in the dashboard. The shortlist accepts at most $0.40 or $0.70 per hour, respectively. Confirm availability and price again at checkout. Start with a short automatic expiry, following the [Lium guide](https://docs.lium.io/pod-users/first-hour). A running pod incurs charges. These tools never rent, extend or delete one.

### Prepare a Linux GPU host

Use x86-64 Linux, Python 3.11 or 3.12, an NVIDIA driver compatible with the vLLM wheel and an isolated environment. Run these commands from a copy of this repository on the pod.

```bash
nvidia-smi
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-gpu.txt
python -m pip check
python -m unittest -v
```

Resolve the public checkpoint commit once per model on a connected machine and reuse the same hash across every host. The following example selects 8B. Replace `8` with `14` for the second checkpoint.

```bash
export MODEL=8
export REVISION="$(python -c 'import json, os, urllib.request as u
url = "https://huggingface.co/api/models/Qwen/Qwen3-" + os.environ["MODEL"] + "B-AWQ"
with u.urlopen(url, timeout=20) as r:
    print(json.load(r)["sha"])')"
printf '%s\n' "$REVISION"
read -rp 'Actual charge for this single-GPU pod in USD/hour: ' HOURLY
export HOURLY
```

### Smoke test

```bash
python prefixatlas.py run --provider lium --profile smoke --model "$MODEL" \
  --revision "$REVISION" --hourly "$HOURLY" --host 1 --repeat 1 --out runs/smoke
python prefixatlas.py report runs/smoke
```

Check both logs, model revision, GPU and driver, response lengths and cached token counts when available. A smoke batch contains only eight measured requests per mode. Keep it out of the study results.

### Collect and compare

```bash
python prefixatlas.py run --provider lium --profile pilot --model "$MODEL" \
  --revision "$REVISION" --hourly "$HOURLY" --host 1 --repeat 1 --out runs/pilot-h1
python prefixatlas.py report runs/pilot-h1 > runs/pilot-h1.csv
```

Use a new directory for every batch. Allow for up to nine measurement hours per pilot batch plus initialization, warmups and teardown. Budget and monitor the rental separately. Repeat on host slots 1 and 2 for each card and checkpoint. Save the results off the pod before deleting it. After copying the two matching folders to the same computer, use their local paths.

```bash
python prefixatlas.py cross runs/4090-h1-8b runs/5090-h1-8b > runs/thresholds.csv
```

Run `extension` after a successful pilot. For host slots 1–2 at repeat 1, it omits the pilot cases. All other host and repeat combinations cover the full grid. Use `full` only for an independent run starting from scratch. See [budget and stopping rules](METHODS.md#compute-plan).

**End billing.** Confirm deletion or expiry in the Lium dashboard. Stopping the Python program only stops the benchmark. Record actual charges, preserve failures and keep server logs private. See the [billing FAQ](https://docs.lium.io/pod-users/faq).

## Classroom replay

The optional classroom profile reuses the synthetic token generator from the CPU audit. Every request contains an 8,192-token prompt and 64 output tokens. Set `--documents` to 1, 2, 4, 8 or 16. Requests cycle through the chosen document prefixes while retaining the same per-request suffix. Use the same model hash and repeat seed across comparisons.

```bash
python prefixatlas.py run --provider lium --model "$MODEL" --revision "$REVISION" \
  --hourly "$HOURLY" --profile classroom --documents 4 --host 1 --repeat 1 \
  --out runs/classroom-4
python prefixatlas.py report runs/classroom-4
```

The script runs one cache-off and one cache-on cell for a given document count. Both have 16 workers and 512 requests. Their combined measurement windows are capped at 30 minutes plus startup, warmup and teardown. Each extra document setting requires another batch. Use a separate budget for these optional runs. The primary pilot and full grid always use one shared document per cell.

## AWS, Azure and Google Cloud

For optional replication on an existing Linux VM, use an [AWS EC2 g6e.2xlarge](https://docs.aws.amazon.com/ec2/latest/instancetypes/ac.html) with one L40S, an [Azure Standard_NC24ads_A100_v4](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/nca100v4-series) with one A100, or a [Google Compute Engine a2-highgpu-1g](https://docs.cloud.google.com/compute/docs/accelerator-optimized-machines) with one 40 GB A100. Region and quota availability vary. Use Docker with NVIDIA Container Toolkit and enough storage for the [vLLM image](https://docs.vllm.ai/en/latest/deployment/docker/) and model. Set `MODEL`, `REVISION` and `HOURLY` as above, using the VM's actual total hourly cost.

```bash
bash cloud.sh aws preview
bash cloud.sh azure preview
bash cloud.sh gcp preview
PROFILE=classroom DOCUMENTS=4 bash cloud.sh gcp preview
```

Choose the command for the current host and replace `preview` with `run` to launch the smoke test. Set `PROFILE=pilot` for a longer replication batch on host slot 1. For the classroom profile, pass `PROFILE=classroom DOCUMENTS=4` to the run command as well. The launcher mounts the project read-only, writes to `runs/` and stores public weights in a Docker volume named `prefixatlas-hf`. It publishes no ports. Use `report` for these batches. The RTX-only `cross` command deliberately rejects them.

No AWS, Azure or Google Cloud API keys are needed by the launcher. It does not provision or deallocate resources. Review the VM, disk and storage charges in the relevant cloud console when finished. These external replications are optional and outside the Lium budget.

## Release checklist

- Copy JSON data and CSV files off ephemeral disks. Inspect each file before publication. Keep rental IDs, host addresses and logs private.
- Record the repository commit, model revision, Python, CUDA, driver and package versions. Capture the environment in a clean environment and remove any private package URLs.
- Keep failed runs, declared exclusions, hourly rates and actual billed seconds alongside the analysis. Label partial coverage.
- Link to Lium and acknowledge its support on every artifact that actually used granted compute.
