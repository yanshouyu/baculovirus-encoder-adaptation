#!/bin/bash
#SBATCH --job-name=probe-v3
#SBATCH --account=def-aucoin
#SBATCH --time=00:55:00
#SBATCH --mem=48G
#SBATCH --cpus-per-task=32
#SBATCH --output=runs/2026-12-17-clean-v3/slurm-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
module load python
module load arrow/23.0.1
source "$HOME/projects/def-aucoin/shouyu/venvs/huggingface/bin/activate"
export PYTHONPATH="$PWD/src" HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:?}" OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS="$OMP_NUM_THREADS"
root=runs/2026-12-17-clean-v3
case "${1:?train or test}" in
    train) python -u scripts/probe_clean_v3.py "$root" train ;;
    test)
        python -u scripts/probe_clean_v3.py "$root" test --freeze-sha256 "${2:?freeze digest}"
        python -u scripts/score_clean_v3.py "$root" "$2"
        ;;
    *) exit 2 ;;
esac
