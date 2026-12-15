#!/bin/bash
# Run `mol pred` over a Mol-1 job file on Delta.
#
#   sbatch CSS/submit_mol1_pred.sh [INPUT_JSON] [OUTPUT_DIR]
#
# Defaults to the single-job file written for verification. Run that one
# first and `collect` it before submitting the full set: the confidence-JSON
# field names and the full_data PAE layout are not yet confirmed.
#
# For the full 173, raise --time well above the hour below. One 264-token
# complex is a few minutes, but that is the only measured point there is --
# scale it from the single-job runtime rather than from this comment.
#
# Deliberately does NOT load cray-python: that module sets PYTHONPATH to its
# own install prefix, which breaks any venv built on another interpreter.

#SBATCH --job-name=mol1_pred
#SBATCH --account=bjua-delta-gpu
#SBATCH --partition=gpuA100x4
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64g
#SBATCH --time=01:00:00
#SBATCH --output=slurm_run_outputs/mol1_pred_%j.out
#SBATCH --error=slurm_run_outputs/mol1_pred_%j.err

set -euo pipefail

# sbatch exports the submitting shell's environment into the job. If
# cray-python was loaded there, PYTHONPATH=/opt/cray/pe/python/<ver> comes
# with it -- that is its install prefix, not a site-packages directory, and
# it breaks any venv built on another interpreter. Cleared here so the job
# does not depend on the submitting shell being clean.
unset PYTHONPATH PYTHON_PATH

WORK="${WORK:-/work/hdd/bjua/agurajapu/mol1_rerank}"
INPUT="${1:-${WORK}/one_job.json}"
OUTPUT="${2:-${WORK}/output}"

VENV="${VENV:-/u/agurajapu/mol1-venv}"
export MOL_ROOT_DIR="${MOL_ROOT_DIR:-/work/hdd/bjua/agurajapu/mol1_data}"

# The fused LayerNorm CUDA extension does not build for sm80 against
# torch 2.13+cu130; the PyTorch implementation is the documented fallback.
export LAYERNORM_TYPE="${LAYERNORM_TYPE:-torch}"

mkdir -p slurm_run_outputs "${OUTPUT}"

# shellcheck disable=SC1091
source "${VENV}/bin/activate"

echo "host       : $(hostname)"
echo "job id     : ${SLURM_JOB_ID:-none}"
echo "input      : ${INPUT}"
echo "output     : ${OUTPUT}"
echo "MOL_ROOT   : ${MOL_ROOT_DIR}"
echo "layernorm  : ${LAYERNORM_TYPE}"
echo "python     : $(which python)"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader || true
echo "jobs in input: $(python -c "import json,sys; print(len(json.load(open('${INPUT}'))))")"
echo

srun mol pred -i "${INPUT}" -o "${OUTPUT}" --need_atom_confidence true

echo
echo "done. Collect with:"
echo "  python CSS/mol1_rerank.py collect --work-dir ${WORK}"
