# Builds and runs what is in a real TurtleBot3. The names of the last stages are those of
# PROFILE. Nothing of ros2-devenv is needed here, and no simulator is in the image.
# See README.md.
FROM ros:lyrical-ros-base@sha256:2c189bf7c3778598c7e3146caaad8a5bef6c68a35994656ba1374248e8bab65f AS robot-driver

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


# What Nav2 and SLAM need to build and to run. Their RViz plugins are among their
# packages, hence RViz.
FROM robot-driver AS robot-onboard
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        gdb \
        libboost-all-dev \
        libceres-dev \
        libgraphicsmagick++1-dev \
        liblapack-dev \
        libomp-dev \
        libqt6statemachine6 \
        libsuitesparse-dev \
        libtbb-dev \
        nlohmann-json3-dev \
        python3-typeshed \
        qt6-base-dev \
        qt6-scxml-dev \
        qtbase5-dev \
        ros-lyrical-angles \
        ros-lyrical-backward-ros \
        ros-lyrical-behaviortree-cpp \
        ros-lyrical-bond \
        ros-lyrical-bondcpp \
        ros-lyrical-cv-bridge \
        ros-lyrical-diagnostic-updater \
        ros-lyrical-geographic-msgs \
        ros-lyrical-interactive-markers \
        ros-lyrical-joint-state-publisher \
        ros-lyrical-laser-geometry \
        ros-lyrical-map-msgs \
        ros-lyrical-nanoflann-vendor \
        ros-lyrical-ompl \
        ros-lyrical-point-cloud-transport \
        ros-lyrical-robot-localization \
        ros-lyrical-rviz-common \
        ros-lyrical-rviz-default-plugins \
        ros-lyrical-rviz-ogre-vendor \
        ros-lyrical-rviz-rendering \
        ros-lyrical-rviz2 \
    && rm -rf /var/lib/apt/lists/*

FROM robot-onboard AS robot-onboard-debug
FROM robot-onboard AS robot-onboard-release
