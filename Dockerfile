# AMSwarmX (ICRA 2024) on ROS Noetic: headless swarm planning benchmark.
#
# Build:
#   docker build -t amswarmx:demo .
# Demo (bundled reference trial + 60 trials with 10 drones against Fig. 6 of the paper, with
# weight_goal, kappa and vel_max of the supplementary PDF):
#   docker run --rm --network none amswarmx:demo
# The same comparison with the YAML as shipped:
#   docker run --rm --network none amswarmx:demo /demo/run_demo.sh shipped
# Any part of Fig. 6 (results in /out as CSV + logs; <out> must be writable by uid 1001):
#   docker run --rm --network none -v <out>:/out amswarmx:demo \
#     python3 /demo/benchmark.py --worlds bookstore room --drones 10 20 30 40 50 \
#     --trials 30 --methods amswarmx --set weight_goal=50000 kappa=2 vel_max=1.73 --out /out
FROM ros:noetic-ros-base-focal

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential python3-yaml libeigen3-dev libyaml-cpp-dev libjsoncpp-dev \
      libqt5svg5-dev qtbase5-dev \
      ros-noetic-octomap ros-noetic-octomap-ros ros-noetic-octomap-server \
      ros-noetic-dynamic-edt-3d ros-noetic-rviz ros-noetic-rqt-gui \
      ros-noetic-cv-bridge ros-noetic-tf ros-noetic-cmake-modules \
    && rm -rf /var/lib/apt/lists/*

ARG JOBS=2
WORKDIR /ws
COPY thirdparty src/thirdparty
RUN . /opt/ros/noetic/setup.sh \
    && catkin_make_isolated -DCMAKE_BUILD_TYPE=Release -j"${JOBS}"

COPY amswarmx src/amswarmx
# Two changes, in the image only; neither touches the planner:
# 1. main() starts a thread that only spins (`while(1);`) and burns one core.
# 2. The first call of publishDataAlgorithm() (display markers) reads probData.sfcc
#    before anything has set it, and then dereferences the still empty x_anchor:
#    a segmentation fault, frequent with 40 or 50 drones. The outline of the
#    free space is not published at step 0, so it is skipped there.
RUN sed -i 's/void waiting(){ while(1);}/void waiting(){}/' src/amswarmx/src/main_am_swarm.cpp \
    && grep -q 'void waiting(){}' src/amswarmx/src/main_am_swarm.cpp \
    && sed -i '/::[[:space:]]*publishDataAlgorithm/,/::[[:space:]]*calculateDistances/ s/if(i == 0 && \(!*prob_data\[i\].sfcc\)/if(i == 0 \&\& sim_iter != 0 \&\& \1/' \
         src/amswarmx/src/runner/run_am_swarm.cpp \
    && test "$(grep -c 'i == 0 && sim_iter != 0 && !*prob_data\[i\].sfcc' src/amswarmx/src/runner/run_am_swarm.cpp)" = 2 \
    && . /ws/devel_isolated/setup.sh \
    && catkin_make_isolated -DCMAKE_BUILD_TYPE=Release -j"${JOBS}"

COPY docker/entrypoint.sh docker/run_demo.sh docker/benchmark.py docker/headless.launch /demo/
RUN chmod 755 /demo/*.sh && useradd -m -u 1001 demo && mkdir /out && chown demo /out

ENV ROS_HOSTNAME=localhost ROS_MASTER_URI=http://localhost:11311 \
    ROSCONSOLE_STDOUT_LINE_BUFFERED=1 PYTHONUNBUFFERED=1
USER demo
WORKDIR /home/demo
ENTRYPOINT ["/demo/entrypoint.sh"]
CMD ["/demo/run_demo.sh"]
