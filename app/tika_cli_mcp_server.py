#!/usr/bin/env python3
"""
Tika CLI MCP server. Wraps the Apache Tika Docker image and exposes an MCP tool
`extract_file` that extracts content and metadata from a file using the
`tika-app` command line.

The server follows the same JSON-RPC protocol as the `simple_mcp_server.py`
implementation but does not depend on a running Tika server; instead it runs
the `tika-app` image on demand.
"""

import sys
import json
import logging
import pathlib
import os
import subprocess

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

# Tool definition for the CLI server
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
                "description": "Desired output format. Defaults to plain text.",
            },
        },
        "required": ["file_path"],
    },
}

# Mapping of output_type to tika CLI option
OUTPUT_FLAGS = {
    "text": "-t",
    "json": "-j",
    "xhtml": "-x",
    "html": "-h",
    "metadata": "-m",
}


def run_tika_cli(file_path: str, output_type: str = "text") -> str:
    """Run the tika-app Docker image on the given file.

    Parameters
    ----------
    file_path: str
        Absolute path to the file.
    output_type: str
        One of the recognised keys in OUTPUT_FLAGS.

    Returns
    -------
    str
        The stdout output of the tika command.
    """
    # Resolve absolute path and ensure file exists
    abs_path = pathlib.Path(file_path).expanduser().resolve()
    if not abs_path.is_file():
        raise FileNotFoundError(f"File not found: {abs_path}")

    # Determine the directory to mount and the relative path inside the container
    mount_dir = abs_path.parent
    rel_path_in_container = abs_path.name

    # Determine the corresponding CLI flag
    flag = OUTPUT_FLAGS.get(output_type, OUTPUT_FLAGS["text"])

    # Construct docker command
    cmd = [
        "docker",
        "run",
        "--rm",
        "-v",
        f"{str(mount_dir)}:/data",
        "tika-app:latest",
        flag,
        f"/data/{rel_path_in_container}",
    ]

    logging.debug(f"Running command: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        error_msg = result.stderr.strip() or "Unknown error"
        raise RuntimeError(f"Tika CLI error: {error_msg}")

    return result.stdout


def main():
    # Oposource: emit server info for opencode
    server_info = {
        "protocolVersion": "0.1.0",
        "name": "tika-cli-mcp-server",
        "version": "0.1.0",
        "capabilities": {"tools": {}},
    }
    print(json.dumps(server_info))
    sys.stdout.flush()
    logging.info("Starting Tika CLI MCP server...")
    # print("Starting Tika CLI MCP server...", file=sys.stderr)
    try:
        while True:
            line = sys.stdin.readline()
            if not line:
                logging.info("EOF reached. Exiting.")
                break
            line = line.strip()
            if not line:
                continue
            logging.info(f"Received: {line}")
            try:
                message = json.loads(line)
            except json.JSONDecodeError as e:
                logging.error(f"Invalid JSON: {e}")
                continue

            # Handle initialize
            if (
                message.get("jsonrpc") == "2.0"
                and message.get("method") == INIT_METHOD
                and "id" in message
            ):
                response = {
                    "jsonrpc": "2.0",
                    "id": message["id"],
                    "result": {
                        "serverInfo": {
                            "protocolVersion": "0.1.0",
                            "name": "tika-cli-mcp-server",
                            "version": "0.1.0",
                            "capabilities": {"tools": {}},
                        }
                    },
                }
                print(json.dumps(response))
                sys.stdout.flush()
                continue

            # Handle initialized notification
            if (
                message.get("jsonrpc") == "2.0"
                and message.get("method") == INIT_NOTIFY
                and "id" not in message
            ):
                # No reply
                continue

            # Handle tools/list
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

            # Handle tools/call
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
                    logging.info(
                        f"Extracting {file_path} with output_type={output_type}"
                    )
                    try:
                        output = run_tika_cli(file_path, output_type)
                        # Build metadata placeholder (could parse but omitted for brevity)
                        result = {
                            "metadata": {},
                            "content": [
                                {
                                    "type": "text",
                                    "text": output,
                                }
                            ],
                        }
                        response = {
                            "jsonrpc": "2.0",
                            "id": message["id"],
                            "result": result,
                        }
                    except Exception as e:
                        response = {
                            "jsonrpc": "2.0",
                            "id": message["id"],
                            "error": {
                                "code": -32000,
                                "message": str(e),
                            },
                        }
                    print(json.dumps(response))
                    sys.stdout.flush()
                    continue
                else:
                    # Unknown tool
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

            # Unknown method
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

    except Exception as e:
        logging.error(f"Server error: {e}")
        print(f"Server error: {e}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
