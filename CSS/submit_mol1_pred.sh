#!/bin/bash
# Run `mol pred` over a Mol-1 job file on Delta.
#
#   sbatch CSS/submit_mol1_pred.sh [INPUT_JSON] [OUTPUT_DIR]      # one file
#   sbatch --array=0-19 CSS/submit_mol1_pred.sh                   # the shards
#
# As an array, each task takes the shard matching its SLURM_ARRAY_TASK_ID:
# $WORK/mol1_jobs_000.json and so on, written by
# `mol1_rerank.py prepare --shards 20`. With no array it falls back to
# $WORK/one_job.json, the single-design verification path, or to an explicit
# INPUT_JSON.
#
# Sizing: one 264-token design measured 3 minutes end to end, so 173 designs
# serially is about nine hours. Twenty shards puts roughly nine designs in
# each task -- about half an hour, comfortably inside the hour below. Add %5
# to the array range to limit how many run at once.
#
# Every task writes into the same output tree, keyed by job name, so `collect`
# reads whatever finished. A task that dies does not cost the others.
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
#SBATCH --output=slurm_run_outputs/mol1_pred_%A_%a.out
#SBATCH --error=slurm_run_outputs/mol1_pred_%A_%a.err

set -euo pipefail

# sbatch exports the submitting shell's environment into the job. If
# cray-python was loaded there, PYTHONPATH=/opt/cray/pe/python/<ver> comes
# with it -- that is its install prefix, not a site-packages directory, and
# it breaks any venv built on another interpreter. Cleared here so the job
# does not depend on the submitting shell being clean.
unset PYTHONPATH PYTHON_PATH

WORK="${WORK:-/work/hdd/bjua/agurajapu/mol1_rerank}"
OUTPUT="${2:-${WORK}/output}"

if [ -n "${1:-}" ]; then
    INPUT="$1"
elif [ -n "${SLURM_ARRAY_TASK_ID:-}" ]; then
    INPUT=$(printf '%s/mol1_jobs_%03d.json' "${WORK}" "${SLURM_ARRAY_TASK_ID}")
else
    INPUT="${WORK}/one_job.json"
fi

if [ ! -f "${INPUT}" ]; then
    echo "no such input: ${INPUT}" >&2
    if [ -n "${SLURM_ARRAY_TASK_ID:-}" ]; then
        echo "Array task ${SLURM_ARRAY_TASK_ID} has no shard. Did prepare run" >&2
        echo "with --shards, and does the array range match the shard count?" >&2
    fi
    exit 1
fi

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
echo "array task : ${SLURM_ARRAY_TASK_ID:-none}"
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
