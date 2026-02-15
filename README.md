# Tika CLI MCP Server

This project adds a lightweight **Model Context Protocol (MCP)** server that exposes the Apache Tika command‑line tool (`tika-app:latest`) via JSON‑RPC. The server runs the **Docker** image on demand, making it easy to extract text and metadata without running a long‑lived Tika server process.

## Features

- Wraps the `tika-app` Docker image, so you don't need to install Java manually.
- Implements the standard MCP protocol – compatible with opencode.
- Provides a single MCP tool: `extract_file`.
- Supports various output formats (text, JSON, XHTML, HTML, raw metadata).

## Prerequisites

| Item | Version | How to install |
|------|---------|----------------|
| Python | 3.8+ | Usually pre‑installed on Unix/Linux/macOS. If missing, install from [python.org](https://www.python.org/downloads/). |
| Docker | latest | Install via your OS package manager or download from [docker.com](https://www.docker.com/products/docker-desktop). |
| opencode (optional) | 0.4+ | Install from the [opencode repo](https://github.com/opencode). |

### Optional: opencode Integration
If you use *opencode* to write your MCP server, you can automatically discover the new server via the opencode configuration. See the section below.

## Installation

```bash
# 1. Clone the repo
git clone https://github.com/your-org/apache-tika-docker-mcp-server.git
cd apache-tika-docker-mcp-server

# 2. (Optional) Create a Python virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies – only tqdm is required for progress logging
pip install tqdm requests
```

> **Note:** The MCP server itself only imports the standard library and `requests`. No additional Python packages are required, so a minimal virtual environment is sufficient.

## Register the MCP Server

The project contains a helper script that writes the MCP server configuration to `~/.mcp/config.json`.

```bash
# Register both the simple server (for the Tika server API) and the CLI server.
python -m app.register_mcp_server \
  --config-path ~/.mcp/config.json \
  --server-path ./app/simple_mcp_server.py \
  --server-path ./app/tika_cli_mcp_server.py
```

This will create (or update) `~/.mcp/config.json` with two servers:

- `tika-mcp-server` – talks to the Tika REST API.
- `tika-cli-server` – runs the Docker image on demand.

## Start the MCP Server

You can run the server manually for debugging:

```bash
python -m app.tika_cli_mcp_server
```

The server expects JSON‑RPC messages on *stdin* and writes responses to *stdout*.

### Running under opencode

opencode automatically launches MCP servers defined in the configuration file. If you want to use the server inside an *opencode* extension, create a `opencode.yml` (or edit your existing one) with a reference to the new server:

```yaml
# opencode.yml
mcp:
  servers:
    - id: tika-cli-server
      transport: stdio
      command: python -m app.tika_cli_mcp_server
      cwd: /path/to/project  # relative to where you run opencode
```

When launching *opencode*, it will read this file, start the server, and your client code can then call `extract_file` via the MCP protocol.

## Example Client Usage

Below is a quick example using the built‑in `python -c` one‑liners.

```bash
# 1. Start the MCP server (background process)
python -m app.tika_cli_mcp_server > server_pipe 2>/dev/null &
SERVER_PID=$!

# 2. Send an RPC request via a pipe
cat <<EOF | python - <<'PY'
import json,sys,os,subprocess

# Prepare the JSON-RPC message
req = {
    "jsonrpc": "2.0",
    "method": "tools/call",
    "id": 42,
    "params": {
        "name": "extract_file",
        "arguments": {
            "file_path": "/absolute/path/to/file.docx",
            "output_type": "text"
        }
    }
}
print(json.dumps(req))
PY
EOF

# 3. After done, kill the server
kill $SERVER_PID
```

The response will contain `content` and an (empty) `metadata` dictionary.

## Troubleshooting

- **Docker not installed?** Install it from the Docker website.
- **Permission errors?** Make sure the file you point to is readable by the user running `docker run`.
- **Large files?** The Docker image processes large documents efficiently but may take a while. Use the `-t` or `-j` flags to control output.

## License

This project is released under the MIT license.

---
