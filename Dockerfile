# Builds and runs the workspace of a simulated TurtleBot3, on top of the common
# image. Nav2, SLAM and the robot model are not in here: they are built from
# source in /ws. See README.md.
FROM ros-dev:lyrical

USER root
# What rosdep asks for the repositories in ws.repos, and gdb. In one command,
# because "rosdep install" is slower and also installs recommended packages.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        gdb \
        libboost-all-dev \
        libceres-dev \
        libceres4t64 \
        libgraphicsmagick++1-dev \
        libomp-dev \
        libqt6statemachine6 \
        libsuitesparse-dev \
        nlohmann-json3-dev \
        python3-typeshed \
        qt6-scxml-dev \
        qtbase5-dev \
        ros-lyrical-ament-cmake-google-benchmark \
        ros-lyrical-angles \
        ros-lyrical-backward-ros \
        ros-lyrical-behaviortree-cpp \
        ros-lyrical-bond \
        ros-lyrical-bondcpp \
        ros-lyrical-diagnostic-updater \
        ros-lyrical-diff-drive-controller \
        ros-lyrical-geographic-msgs \
        ros-lyrical-joint-state-broadcaster \
        ros-lyrical-joint-state-publisher \
        ros-lyrical-nanoflann-vendor \
        ros-lyrical-ompl \
        ros-lyrical-point-cloud-transport-plugins \
        ros-lyrical-robot-localization \
        ros-lyrical-test-msgs \
    && rm -rf /var/lib/apt/lists/*

# Manual operation. Separate, so that the packages above stay as they are and the
# workspace does not need a new build.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ros-lyrical-joy-linux \
        ros-lyrical-teleop-twist-joy \
        ros-lyrical-twist-mux \
    && rm -rf /var/lib/apt/lists/*

COPY --chmod=644 colcon-defaults.yaml /usr/local/share/colcon-defaults.yaml
ENV COLCON_DEFAULTS_FILE=/usr/local/share/colcon-defaults.yaml
USER ubuntu

COPY --chmod=755 navigate.py /usr/local/bin/tb3-navigate
COPY --chmod=755 joy.py /usr/local/bin/tb3-joy
COPY --chmod=644 joy_launch.py teleop_launch.py teleop.yaml /usr/local/share/
