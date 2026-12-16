#!/usr/bin/env bash
# Run on an existing one-GPU VM. No infrastructure creation or deletion.
set -euo pipefail
cd -- "$(dirname -- "$0")"
provider=${1:-}
action=${2:-preview}
case "$provider" in
  aws)   target='EC2 g6e.2xlarge / L40S' ;;
  azure) target='Standard_NC24ads_A100_v4 / A100' ;;
  gcp)   target='Compute Engine a2-highgpu-1g / A100' ;;
  *) echo "Usage: bash cloud.sh aws|azure|gcp [preview|run]" >&2; exit 2 ;;
esac
[[ "$action" == preview || "$action" == run ]] || exit 2
: "${REVISION:?Set REVISION to a full model commit hash}"
: "${HOURLY:?Set HOURLY to the all-in VM rate in USD per hour}"
[[ "$REVISION" =~ ^[0-9a-f]{40}$ ]] || exit 2
model=${MODEL:-8}
profile=${PROFILE:-smoke}
[[ "$model" == 8 || "$model" == 14 ]] || exit 2
[[ "$profile" == smoke || "$profile" == pilot || "$profile" == classroom ]] || exit 2
documents=${DOCUMENTS:-1}
[[ "$documents" =~ ^(1|2|4|8|16)$ ]] || exit 2
[[ "$profile" == classroom || "$documents" == 1 ]] || exit 2
batch="${provider}-${model}b-${profile}-d${documents}-$(date -u +%Y%m%dT%H%M%SZ)"
args=(docker run --rm --init --gpus all --shm-size=8g
  --mount "type=bind,src=$PWD,dst=/atlas,readonly"
  --mount "type=bind,src=$PWD/runs,dst=/results"
  --mount "type=volume,src=prefixatlas-hf,dst=/root/.cache/huggingface"
  -w /atlas --entrypoint python3 vllm/vllm-openai:v0.16.0
  prefixatlas.py run --provider "$provider" --model "$model"
  --revision "$REVISION" --hourly "$HOURLY" --profile "$profile"
  --host 1 --repeat 1 --documents "$documents" --out "/results/$batch")
echo "Target $target"
if [[ "$action" == preview ]]; then
  printf '%q ' "${args[@]}"
  printf '\n'
else
  mkdir -p runs
  "${args[@]}"
  echo "Saved runs/$batch"
fi
