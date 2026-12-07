# Attack-generator image: standard open-source traffic tools for the isolated testbed only.
FROM ubuntu:22.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      hping3 slowhttptest wget ca-certificates iproute2 && rm -rf /var/lib/apt/lists/*
