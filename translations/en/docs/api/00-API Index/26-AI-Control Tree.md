> English translation of [docs/api/00-接口目录/26-AI-控制树.md](../../../../../docs/api/00-接口目录/26-AI-控制树.md). The Chinese original is authoritative.

# AI: Control Tree (Tools Shared by All Three Kinds of Agent)

<!-- Generated from the endpoint registry (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not edit by hand:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

5 endpoints. Belongs to the [endpoint index](../00-API%20Index.md); see there for the values of "Who can use", "Owner" and "Who is using". The `/api/v1` prefix is omitted from the addresses.

| Method | Address | Who can use | Owner | Who is using | Description | Old address | Handler |
|---|---|---|---|---|---|---|---|
| GET | `/ai/control/tools` | closed | library | agent | Tools registered for the agent: the four control tools (list / read / write / invoke) and shortcuts (read_pages, search_book…) |  | `ai_control::tools_route` |
| POST | `/ai/control/list` | closed | library | agent | Lists the nodes under one directory of the control tree (those visible to this session) |  | `ai_control::list_route` |
| POST | `/ai/control/read` | closed | library | agent | Reads one state node |  | `ai_control::read_route` |
| POST | `/ai/control/write` | closed | library | agent | Changes one state node (at present none can be changed by AI; returns not_writable) |  | `ai_control::write_route` |
| POST | `/ai/control/invoke` | closed | library | agent | Invokes an action (reading the book, memory, changing the translation; changing the translation asks the user via the bridge by default) |  | `ai_control::invoke_route` |
