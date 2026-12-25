# AI Agent

FastAPI entry point: `main.py`.

- Calls the OpenAI-compatible FreeLLMAPI endpoint using settings from `.env`.
- Connects to `crm-mcp` and `knowledge-mcp` through MCP Streamable HTTP.
- Orchestrates five MCP tools according to `skills.md`.
- Validates AI output deterministically before saving a draft.
- Exposes `/health`, `/metrics`, `/analyze`, `/draft/{request_id}`, `/review`, and `/audit/error`.

The API key is supplied only through the environment. Do not store secrets in source code or workflow exports.
