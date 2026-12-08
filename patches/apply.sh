#!/usr/bin/env bash
# 把上游 sonnets 改成「可在 CI 里无签名编译出 IPA」的形态。
# 用法: bash patches/apply.sh <src_dir> <min_ios>
set -euo pipefail

SRC="${1:?src dir required}"
MIN_IOS="${2:-18.0}"

python3 "$(dirname "$0")/patch.py" "$SRC" "$MIN_IOS"
