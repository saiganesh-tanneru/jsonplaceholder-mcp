# JSONPlaceholder MCP Server

A production-grade Model Context Protocol (MCP) server written in Python that exposes the [JSONPlaceholder API](https://jsonplaceholder.typicode.com) to LLMs. It features a layered architecture, dynamic transport support (stdio/SSE), observability, and robust security middleware.

---

## Features

- **Full CRUD operations**: Exposes standard endpoints (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`) as MCP tools.
- **Dynamic Dual Transport**:
  - **`stdio`** (default): High-performance, secure standard input/output transport for clients like **Claude Code** and **MCP Inspector**.
  - **`HTTP/SSE`**: Streamable HTTP Server-Sent Events transport for web integrations.
- **Enterprise Middleware**:
  - OAuth 2.0 token introspection.
  - DNS rebinding / origin sanitization protection.
- **Observability & Monitoring**:
  - Distributed tracing with **OpenTelemetry** spans.
  - Performance and call volume tracking with **Prometheus** metrics.
- **Tested**: Robust unit testing suite using `pytest` and `pytest-asyncio` with 100% mock layers.

---

## Architecture

This project is built following a clean, layered architecture separating core concerns:

```
[MCP Client]
     │
     ├── stdio (standard input/output)
     └── http/sse (with Origin Validation & OAuth middleware)
     ▼
[Tools Layer] (src/jsonplaceholder_mcp/tools/posts.py)
     │   Exposes @mcp.tool() hooks and Prometheus tracking
     ▼
[Service Layer] (src/jsonplaceholder_mcp/services/post_service.py)
     │   Handles business logic and OpenTelemetry tracing
     ▼
[Repository Layer] (src/jsonplaceholder_mcp/repositories/post_repo.py)
     │   Asynchronous API calls via aiohttp.ClientSession
     ▼
[JSONPlaceholder API] (https://jsonplaceholder.typicode.com)
```

---

## Installation & Setup

Ensure you have [uv](https://astral.sh/uv) (fast Python package installer) installed.

### 1. Initialize Virtual Environment & Install Dependencies
```bash
# Create venv and install package in editable dev mode
uv venv && uv pip install -e ".[dev]"
```

### 2. Configure Environment Variables
Copy the template and adjust settings in `.env`:
```bash
cp .env.example .env
```

### 3. Run Tests
Validate the setup by running the test suite:
```bash
uv run pytest
```

---

## Exposed MCP Tools

| Tool Name | HTTP Method | REST Route | Description |
|---|---|---|---|
| `get_posts` | `GET` | `/posts` | Retrieves all posts. |
| `get_post` | `GET` | `/posts/{id}` | Gets a single post by ID. |
| `get_post_comments` | `GET` | `/posts/{id}/comments` | Gets comments for a post. |
| `get_comments_by_post` | `GET` | `/comments?postId={id}` | Gets comments filtered by query parameter. |
| `create_post` | `POST` | `/posts` | Creates a new post. |
| `update_post` | `PUT` | `/posts/{id}` | Fully replaces/updates a post. |
| `patch_post` | `PATCH` | `/posts/{id}` | Partially updates a post. |
| `delete_post` | `DELETE` | `/posts/{id}` | Deletes a post. |

---

## How to Run

### Mode A: Stdio Transport (Recommended for MCP Clients)
Runs the server over standard input/output. This is lightweight, secure, and requires no port configuration.
```bash
uv run jsonplaceholder-mcp
```
*(Alternatively: `MCP_TRANSPORT=stdio uv run jsonplaceholder-mcp`)*

### Mode B: HTTP/SSE Transport
Runs the server over HTTP SSE on port `8000`, exposes Prometheus scraping at `/metrics`, and enables the OAuth middleware pipeline.
```bash
MCP_TRANSPORT=sse uv run jsonplaceholder-mcp
```

---

## Client Integration

### 1. Claude Desktop & Claude Code Configuration
Add the server to your `mcpServers` configuration file:

```json
{
  "mcpServers": {
    "jsonplaceholder": {
      "command": "uv",
      "args": ["run", "jsonplaceholder-mcp"],
      "cwd": "/absolute/path/to/jsonplaceholder-mcp"
    }
  }
}
```

### 2. Test with MCP Inspector
Start the MCP Inspector to interactively debug and run your tools in a web interface:
```bash
npx @modelcontextprotocol/inspector uv run jsonplaceholder-mcp
```
Open the output URL (usually `http://localhost:5173`) in your browser to test the tools.
