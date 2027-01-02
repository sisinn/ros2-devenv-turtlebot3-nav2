# The images for a real TurtleBot3. <PROFILE>-build is for the PC, which builds there what
# the robot needs. <PROFILE> is for the robot and only runs it: it has no compiler.
# Nothing of ros2-devenv is needed here. See README.md.

# ---- To build ----
FROM ros:lyrical-ros-base@sha256:2c189bf7c3778598c7e3146caaad8a5bef6c68a35994656ba1374248e8bab65f AS robot-driver-build

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ros-lyrical-dynamixel-sdk \
        ros-lyrical-tf2-geometry-msgs \
        ros-lyrical-turtlebot3-msgs \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /ws


# For Nav2 and SLAM, without RViz
FROM robot-driver-build AS robot-onboard-build
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libboost-all-dev \
        libceres-dev \
        libgraphicsmagick++1-dev \
        liblapack-dev \
        libomp-dev \
        libsuitesparse-dev \
        libtbb-dev \
        nlohmann-json3-dev \
        python3-typeshed \
        ros-lyrical-angles \
        ros-lyrical-backward-ros \
        ros-lyrical-behaviortree-cpp \
        ros-lyrical-bond \
        ros-lyrical-bondcpp \
        ros-lyrical-cv-bridge \
        ros-lyrical-diagnostic-updater \
        ros-lyrical-geographic-msgs \
        ros-lyrical-interactive-markers \
        ros-lyrical-laser-geometry \
        ros-lyrical-map-msgs \
        ros-lyrical-nanoflann-vendor \
        ros-lyrical-ompl \
        ros-lyrical-point-cloud-transport \
        ros-lyrical-robot-localization \
    && rm -rf /var/lib/apt/lists/*

FROM robot-onboard-build AS robot-onboard-debug-build
FROM robot-onboard-build AS robot-onboard-release-build

# ---- To run, in the robot ----
FROM ros:lyrical-ros-core@sha256:f23796e56651cae1abfcace9f60d92874ff3fb55dffd20c205ae35ce2aea17ab AS robot-driver

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ros-lyrical-coin-d4-driver \
        ros-lyrical-dynamixel-sdk \
        ros-lyrical-rmw-zenoh-cpp \
        ros-lyrical-robot-state-publisher \
        ros-lyrical-tf2-geometry-msgs \
        ros-lyrical-teleop-twist-joy \
        ros-lyrical-turtlebot3-msgs \
        ros-lyrical-twist-mux \
        ros-lyrical-xacro \
    && rm -rf /var/lib/apt/lists/*
# The same command as in the image for the PC
COPY --chmod=755 <<'EOF' /usr/local/bin/ros-env
#!/bin/bash
# Load ROS and, once it is there, the workspace. Then run the given command.
. /opt/ros/lyrical/setup.bash
if [ -f /ws/install/setup.bash ]; then . /ws/install/setup.bash; fi
exec "$@"
EOF
WORKDIR /ws
ENTRYPOINT ["ros-env"]
# The router, which connects all nodes here with those on the PC
CMD ["/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd"]


# The libraries of Nav2 and SLAM. What is added to the stage for building may be needed
# here too. cv_bridge is left out on purpose: it brings 1.4 GB of OpenCV, only for
# PhotoAtWaypoint, a plugin of nav2_waypoint_follower that is not used by default.
FROM robot-driver AS robot-onboard
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libboost-thread1.90.0 \
        libceres4t64 \
        libgraphicsmagick++-q16-12t64 \
        libomp5 \
        libtbb12 \
        ros-lyrical-backward-ros \
        ros-lyrical-behaviortree-cpp \
        ros-lyrical-bond \
        ros-lyrical-bondcpp \
        ros-lyrical-diagnostic-updater \
        ros-lyrical-geographic-msgs \
        ros-lyrical-interactive-markers \
        ros-lyrical-laser-geometry \
        ros-lyrical-map-msgs \
        ros-lyrical-ompl \
        ros-lyrical-point-cloud-transport \
        ros-lyrical-robot-localization \
        ros-lyrical-tf2-sensor-msgs \
    && rm -rf /var/lib/apt/lists/*

FROM robot-onboard AS robot-onboard-release
FROM robot-onboard AS robot-onboard-debug
RUN apt-get update \
    && apt-get install -y --no-install-recommends gdb \
    && rm -rf /var/lib/apt/lists/*
