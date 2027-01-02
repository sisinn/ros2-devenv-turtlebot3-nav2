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
# compose.yaml mounts the packages in src on these folders, which stay empty here.
# Without them, the container does not start.
mkdir -p "$ws/src/bringup/tb3_operation" "$ws/src/simulation/gazebo_turning_2dlidar_system" \
  "$ws/src/simulation/tb3_gazebo" "$ws/src/robot/tb3_robot"
# Results from before there were profiles are those of gazebo. Their paths in the
# container stay the same, so they need no new build.
if [ -d "$ws/install" ] && [ ! -e "$ws/out" ]; then
  mkdir -p "$ws/out/gazebo"
  for folder in build install log; do
    if [ -d "$ws/$folder" ]; then mv "$ws/$folder" "$ws/out/gazebo/"; fi
  done
fi
# The results of each profile, and where the container mounts them
mkdir -p "$ws/build" "$ws/install" "$ws/log"
for file in colcon/*.yaml; do
  profile="$ws/out/$(basename "$file" .yaml)"
  mkdir -p "$profile/build" "$profile/install" "$profile/log"
done
# Empty in workspaces from when environment was mounted too. vcs would skip it.
if [ -d "$ws/src/environment" ]; then
  rmdir --ignore-fail-on-non-empty "$ws/src/environment"
fi
# Repositories that are there already stay as they are
uvx --from vcs2l vcs import --skip-existing --input ws.repos "$ws/src"
# Without the panel for RViz, slam_toolbox can be built where there is no RViz: in the
# robot. The patch only adds the option. It stops here if it does not fit the version.
patch="$PWD/patches/slam_toolbox.patch"
slam="$ws/src/localization/slam_toolbox"
if ! git -C "$slam" apply --reverse --check "$patch" 2>/dev/null; then
  git -C "$slam" apply "$patch"
fi
# Tell which repositories are not at the version in ws.repos. They are not switched
# here, because somebody may be working in them.
differs="$(awk '/^  [^ #].*:$/ {sub(/:$/, "", $1); name = $1} $1 == "version:" {print name, $2}' ws.repos |
  while read -r name version; do
    repo="$ws/src/$name"
    # A version can also be a branch that is only on the server
    wanted="$(git -C "$repo" rev-parse -q --verify "$version^{commit}" ||
      git -C "$repo" rev-parse -q --verify "origin/$version^{commit}" || true)"
    if [ "$(git -C "$repo" rev-parse HEAD)" != "$wanted" ]; then
      echo "  $repo: $(git -C "$repo" describe --tags --always), ws.repos: $version"
    fi
  done)"
if [ -n "$differs" ]; then
  cat >&2 <<MESSAGE

WARNING: not at the version in ws.repos, and left as they are:
$differs
If you did not intend this, save your changes there, then switch each of them and build:
  git -C <folder> fetch --tags origin && git -C <folder> switch --detach <version>
MESSAGE
fi
