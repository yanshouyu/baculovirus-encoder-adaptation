#!/bin/bash
#SBATCH --job-name=nt-test-extract
#SBATCH --account=def-aucoin_gpu
#SBATCH --time=00:40:00
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4
#SBATCH --gpus=h100:1
#SBATCH --output=runs/2026-12-16-test-evaluation/slurm-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
module load python
module load arrow/23.0.1
source "$HOME/projects/def-aucoin/shouyu/venvs/huggingface/bin/activate"
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
python scripts/extract_test_duration.py --include-test "$@"
