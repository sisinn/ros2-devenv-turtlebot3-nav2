# Autonomous navigation of a simulated TurtleBot3, on top of the common image.
# See README.md.
FROM ros-dev:lyrical

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ros-lyrical-nav2-bringup \
        ros-lyrical-nav2-minimal-tb3-sim \
        ros-lyrical-nav2-simple-commander \
        ros-lyrical-navigation2 \
        ros-lyrical-slam-toolbox \
    && rm -rf /var/lib/apt/lists/*
USER ubuntu

COPY --chmod=755 navigate.py /usr/local/bin/tb3-navigate
