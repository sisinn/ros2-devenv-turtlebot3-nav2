#!/bin/sh
# Create the workspace next to this repository and fetch what ws.repos lists.
# Needs uv. ROS_WS, from the environment or .env, puts it somewhere else.
set -eu
cd "$(dirname "$(readlink -f "$0")")"
if [ -z "${ROS_WS:-}" ] && [ -f .env ]; then
  ROS_WS="$(sed -n 's/^ROS_WS=//p' .env | tail -n 1)"
fi
ws="${ROS_WS:-../ros_ws}"
mkdir -p "$ws/src"
# Repositories that are there already stay as they are
uvx --from vcs2l vcs import --skip-existing --input ws.repos "$ws/src"
