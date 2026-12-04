#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    printf 'Usage: bash %s /path/to/humanframe-core /path/to/output.zip\n' "$0" >&2
    exit 2
fi

project_dir=$(cd -- "$(dirname -- "$0")/.." && pwd)
core_dir=$(cd -- "$1" && pwd)
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT

cp "$project_dir/humanframe/app.py" "$project_dir/humanframe/humanframe.json" "$stage/"
mkdir "$stage/src"
cp -R "$project_dir/src/dementia_care_robot" "$stage/src/"
printf '%s\n' 'cryptography>=38' > "$stage/requirements.txt"

python3 "$core_dir/tools/package-app.py" "$stage" "$2"
