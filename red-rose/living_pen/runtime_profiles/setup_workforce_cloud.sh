#!/usr/bin/env bash
# Explicit owner-approved setup; run in an authorized clean cloud checkout.
set -euo pipefail
if [[ "${1:-}" != "--approve-setup" || -z "${2:-}" ]]; then
  echo "Usage: bash setup_workforce_cloud.sh --approve-setup NEW_EXTERNAL_DIRECTORY" >&2
  exit 2
fi
for command in python ruby node npm git ffmpeg ffprobe; do
  command -v "$command" >/dev/null || { echo "Missing required tool: $command" >&2; exit 3; }
done
node -e 'if(Number(process.versions.node.split(".")[0])<22)process.exit(1)'
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$2"
mkdir "$root"
root="$(cd "$root" && pwd)"
cp "$here/nadesiko/package.json" "$here/nadesiko/package-lock.json" "$root/"
npm ci --prefix "$root" --ignore-scripts --no-audit --no-fund
git clone --no-checkout https://github.com/hoge1e3/tonyu2-compiler.git "$root/tonyu"
git -C "$root/tonyu" checkout --detach 37555ff3a076b125168f454a8ecd35b944b683ac
npm ci --prefix "$root/tonyu" --ignore-scripts --no-audit --no-fund
export LIVING_PEN_NADESIKO_ROOT="$root" LIVING_PEN_TONYU_COMPILER="$root/tonyu"
export LIVING_PEN_NADESIKO_REQUIRED=1
cd "$here/../.."
python -m unittest -v test_pen_language_workers test_pen_nadesiko_worker test_pen_tonyu_probe test_pen_workforce_director
printf 'Native tests completed. Configure Nadesiko directory %s and Tonyu directory %s\n' "$root" "$root/tonyu"
command -v blender >/dev/null || echo "Blender missing; cinematic render unavailable."
