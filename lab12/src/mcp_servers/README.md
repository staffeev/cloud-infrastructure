# MCP servers

Both servers use MCP Streamable HTTP on container port 8000.

- `crm_server.py` exposes `get_event_request`, `get_volunteer_candidates`, `save_staffing_draft`, and `review_staffing_draft`. Demo records are read from `src/data`; draft and review state is persisted in shared `src/runtime`.
- `knowledge_server.py` exposes `get_staffing_policy` and reads the policy file read-only.

The two servers are separate Compose services and are called by the FastAPI agent. n8n does not call external CRM systems directly.
