#!/usr/bin/env python3
"""
Tika CLI MCP server. Wraps the Apache Tika Docker image and exposes an MCP tool
`extract_file` that extracts content and metadata from a file using the Tika CLI.

The server follows the MCP specification (2025‑11‑25) and communicates via
JSON‑RPC over stdio.
"""

import sys
import json
import logging
import pathlib
import subprocess
import time

# Configure logging
logging.basicConfig(
    filename="tika_cli_mcp_server.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

# MCP method names
INIT_METHOD = "initialize"
INIT_NOTIFY = "initialized"
TOOL_LIST_METHOD = "tools/list"
TOOL_CALL_METHOD = "tools/call"

# Tool definition
TOOL_DEFINITION = {
    "name": "extract_file",
    "description": "Extract content and metadata from a file using the Apache Tika CLI Docker image.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Absolute path to the file to extract.",
            },
            "output_type": {
                "type": "string",
                "enum": ["text", "json", "xhtml", "html", "metadata"],
                "description": "Desired output format (default: text).",
            },
        },
        "required": ["file_path"],
    },
}

# Mapping of output_type to Tika CLI flags
OUTPUT_FLAGS = {
    "text": "-t",
    "json": "-j",
    "xhtml": "-x",
    "html": "-h",
    "metadata": "-m",
}


def run_tika_cli(file_path: str, output_type: str = "text") -> str:
    """Run the tika-app Docker image on the given file and return stdout."""
    abs_path = pathlib.Path(file_path).expanduser().resolve()
    if not abs_path.is_file():
        raise FileNotFoundError(f"File not found: {abs_path}")
    mount_dir = abs_path.parent
    rel_name = abs_path.name
    flag = OUTPUT_FLAGS.get(output_type, OUTPUT_FLAGS["text"])  # fallback to text
    cmd = [
        "docker",
        "run",
        "--rm",
        "-v",
        f"{mount_dir}:/data",
        "tika-app:latest",
        flag,
        f"/data/{rel_name}",
    ]
    logging.debug(f"Running Tika CLI: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "Tika CLI error")
    return result.stdout


def main():
    # Discovery information – top‑level fields required by MCP spec
    discovery_info = {
        "protocolVersion": "2025-11-25",
        "name": "tika-cli-mcp-server",
        "version": "0.1.0",
        "capabilities": {"tools": {"listChanged": True}},
    }
    # Emit discovery payload (required for Opencode auto‑discovery)
    print(json.dumps(discovery_info))
    sys.stdout.flush()
    logging.info("tika-cli-mcp-server started – waiting for JSON‑RPC messages")

    # Process JSON‑RPC messages
    while True:
        line = sys.stdin.readline()
        if not line:
            # No input (EOF) – keep the server alive; sleep briefly then continue
            time.sleep(0.5)
            continue
        line = line.strip()
        if not line:
            continue
        logging.debug(f"Received line: {line}")
        try:
            message = json.loads(line)
        except json.JSONDecodeError as e:
            logging.error(f"Invalid JSON: {e}")
            continue
        logging.debug(f"Received line: {line}")
        try:
            message = json.loads(line)
        except json.JSONDecodeError as e:
            logging.error(f"Invalid JSON: {e}")
            continue
        # ... (rest unchanged)

        # initialize request – respond with serverInfo containing the same fields
        if (
            message.get("jsonrpc") == "2.0"
            and message.get("method") == INIT_METHOD
            and "id" in message
        ):
            response = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "result": {
                    "protocolVersion": discovery_info["protocolVersion"],
                    "capabilities": discovery_info["capabilities"],
                    "serverInfo": {
                        "name": discovery_info["name"],
                        "title": "Tika CLI MCP Server",
                        "version": discovery_info["version"],
                        "description": "MCP server wrapping Apache Tika CLI to extract content and metadata",
                    },
                },
            }
            print(json.dumps(response))
            sys.stdout.flush()
            continue

        # initialized notification – no response needed
        if (
            message.get("jsonrpc") == "2.0"
            and message.get("method") == INIT_NOTIFY
            and "id" not in message
        ):
            continue

        # tools/list – return list of tools
        if (
            message.get("jsonrpc") == "2.0"
            and message.get("method") == TOOL_LIST_METHOD
            and "id" in message
        ):
            response = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "result": {"tools": [TOOL_DEFINITION]},
            }
            print(json.dumps(response))
            sys.stdout.flush()
            continue

        # tools/call – invoke the extract_file tool
        if (
            message.get("jsonrpc") == "2.0"
            and message.get("method") == TOOL_CALL_METHOD
            and "id" in message
        ):
            params = message.get("params", {})
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            if tool_name == TOOL_DEFINITION["name"]:
                file_path = arguments.get("file_path")
                output_type = arguments.get("output_type", "text")
                try:
                    output = run_tika_cli(file_path, output_type)
                    result = {
                        "metadata": {},
                        "content": [{"type": "text", "text": output}],
                    }
                    response = {"jsonrpc": "2.0", "id": message["id"], "result": result}
                except Exception as e:
                    response = {
                        "jsonrpc": "2.0",
                        "id": message["id"],
                        "error": {"code": -32000, "message": str(e)},
                    }
                print(json.dumps(response))
                sys.stdout.flush()
                continue
            else:
                response = {
                    "jsonrpc": "2.0",
                    "id": message["id"],
                    "error": {
                        "code": -32601,
                        "message": f"Tool not found: {tool_name}",
                    },
                }
                print(json.dumps(response))
                sys.stdout.flush()
                continue

        # unknown method – return standard JSON‑RPC error
        if "id" in message:
            response = {
                "jsonrpc": "2.0",
                "id": message["id"],
                "error": {
                    "code": -32601,
                    "message": f"Method not found: {message.get('method')}",
                },
            }
            print(json.dumps(response))
            sys.stdout.flush()
            continue
    return 0


if __name__ == "__main__":
    sys.exit(main())
