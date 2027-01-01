#!/bin/sh
# Create the workspace next to this repository and fetch what ws.repos lists.
# Needs uv. ROS_WS, from the environment or .env, puts it somewhere else.
set -eu
cd "$(dirname "$(readlink -f "$0")")"
if ! command -v uvx >/dev/null; then
  echo 'uvx not found: install uv (see the README), then open a new terminal' >&2
  exit 1
fi
if [ -z "${ROS_WS:-}" ] && [ -f .env ]; then
  ROS_WS="$(sed -n 's/^ROS_WS=//p' .env | tail -n 1)"
fi
ws="${ROS_WS:-../ros_ws}"
# compose.yaml mounts src/tb3_operation and environment on these folders, which
# stay empty here. Without them, Docker would create them as root.
mkdir -p "$ws/src/bringup/tb3_operation" "$ws/src/environment"
# Repositories that are there already stay as they are
uvx --from vcs2l vcs import --skip-existing --input ws.repos "$ws/src"
