# Dockerfile for the Tika CLI MCP server
# ---------------------------------------
# This Dockerfile builds an image that contains the Python runtime, the application
# code (the MCP server and its dependencies) and the Apache Tika Docker image
# (used as a side‑car through ``docker run``).  The image is small – it starts
# from a slim Python base and only pulls the Tika image lazily when the server
# is run.
#
# Usage:
#   docker build -t tika-cli-mcp-server .
#   docker run --rm -it tika-cli-mcp-server
#
# The container will listen on stdin/stdout for JSON‑RPC calls.

FROM python:3.11-slim AS build

# Install minimal build utilities (if you want to add optional packages later)
RUN apt-get update && \
    apt-get install -y --no-install-recommends git && \
    rm -rf /var/lib/apt/lists/*

# Copy the application source
COPY . /opt/mcp
WORKDIR /opt/mcp

# Install Python dependencies (only requests is needed for the Tika client)
RUN pip install --no-cache-dir requests

# Expose the server entrypoint
ENTRYPOINT ["python", "-m", "app.tika_cli_mcp_server"]
