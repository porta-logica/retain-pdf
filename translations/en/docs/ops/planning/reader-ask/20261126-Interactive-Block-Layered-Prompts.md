> English translation of [docs/ops/planning/reader-ask/20261126-互动块分层提示词.md](../../../../../../docs/ops/planning/reader-ask/20261126-互动块分层提示词.md). The Chinese original is authoritative.

# Interactive Blocks (OpenUI) and Layered Prompts in Responses

2026-11-26. Users will integrate [Open Intelligent UI](https://github.com/thesysdev/open-intelligent-ui) (MIT) into the question window. In addition to text, the response can include interactive elements like sliders to see how results change, flashcards, comparison tables, charts, diagrams, and step-by-step demonstrations. Users have defined three key aspects:

1. **Always Enabled:** Interactive blocks are enabled by default for each conversation.
2. **No External Components:**  Image components (`Image`) and YouTube functionality are removed. The HtmlView component (a small web page running in a sandbox) is retained. Maps and image search are not part of the component library.
3. **Layered Prompts:**  The entire documentation is not included in each session (the full documentation is approximately 9-10k tokens, which is too much and distracting). The backend will design and implement the layered prompt system.

## What it is, and which parts we use

OpenUI uses a small language called OpenUI Lang (`root = Col([...])`, `$variable`, `@function`) to output interactive elements. The frontend renderer converts this into React components.
Open Intelligent UI is a demonstration application (Next.js, with a built-in chat interface). We **will not use its chat interface** (replacing it would break the ACP, local agent, page references, and conversation history).
We will only use three packages:

| Package | Version | Who uses it | Function |
|---|---|---|---|
| `@openuidev/react-lang` | 1.2.0 | Frontend (question window package) | Renderer: Renders OpenUI Lang into React components, supports streaming. |
| `@openuidev/intelligent-ui-library` | 0.0.3 | Frontend; for generating documentation | Component library (50 components, 59 `@` functions), rules, and examples for documentation. |
| `@openuidev/lang-core` | 1.2.0 | Backend (`openui_check`) | Parser: `createParser(component library JSON schema, "Col")`, reports errors such as incorrect component names or parameters. |

**Telemetry:** `lang-core` includes optional telemetry (10% sampling for documentation generation and parsing, sending data to PostHog along with a project hash derived from the git remote URL) running in Node.
**Default is off** - must set `OPENUI_RUNTIME_TELEMETRY_ENABLED=1` to enable. Telemetry is disabled in browsers (where `window` and `document` are available).
We explicitly disable telemetry in all Node environments (frontend generation scripts, backend `openui_check`) by setting `OPENUI_TELEMETRY_DISABLED=1` and `DO_NOT_TRACK=1`.
Its command-line tool, `@openuidev/cli`, includes PostHog integration, which we will not use.

## How to include it in responses

The response remains in Markdown format.  Interactive elements are placed within code blocks with the language specified as `openui-lang`:

```markdown
Fock equation: each iteration, the energy decreases slightly:

```openui-lang
root = Col([title, slider, chart])
$n = 3
...
```

Drag the slider to see the energy for the first few iterations.
```

The frontend (`frontend/packages/ask`) renders these code blocks into interactive elements. The renderer is loaded only when the block is first encountered. If rendering fails (due to an error), the original text is displayed along with a "Fix it" button, which sends the parsing error to the agent.
Buttons within interactive blocks, such as `@ToAssistant("…")`, are sent as the user's next question. `@OpenUrl` opens HTTP(S) links in a new tab without an opener.

## Layering

The frontend generates components from the component library, which are stored in `contracts/openui/` (shared between frontend and backend; **frontend generates, backend is read-only**):

- **`ask-openui-prompt.v1.json`**:
  - `intro`: **L0 Capability Declaration** (approximately 450 tokens).  Describes when to use interactive blocks, how to package them, "use `openui_spec` to get the documentation before writing, and use `openui_check` to verify after writing," and a directory of available sections (each with a one-sentence description and approximate token count). **Included in every session.**
  - `sections`: Layered documentation, retrieved by the agent based on the `id`:

    | id | Content | Approximate tokens |
    |---|---|---|
    | `core` | Syntax, component signatures, button actions, writing order, checklist for verification (**must be retrieved when first writing**). | 1100 |
    | `components:layout` / `text` / `inputs` / `data` / `play` / `drawing` | Signatures and usage of six groups of components. | 75–760 |
    | `functions:builtin` / `lists` / `numbers` / `text` / `dates` / `data` | Functions, categorized. | 330–550 |
    | `rules` | Style rules (from the component library, removing the two rules related to images and adding four rules: optional, in Chinese, no external images or videos, use `@ToAssistant` in Chinese first-person). | 1360 |
    | `examples:1` / `2` / `3` | Complete examples (small tools, combined pages, step-by-step diagrams). | 260–850 |

  - Also includes `version`, `sources` (OpenUI package versions), `fence` (`openui-lang`), `root` (`Col`), and `removed_components`.
- **`ask-openui-library.v1.json`**: JSON schema for the component library (`library.toJSONSchema()`), used by `openui_check` with `createParser`.

For a regular question, only L0 is included. If you want to create an interactive block, you'll typically retrieve `core` plus two or three component groups and one or two function categories, totaling approximately 3k tokens (compared to the original 9-10k).
Retrieved sections are stored in the conversation history and cached for subsequent rounds.

Generation: `npm run generate:openui --workspace @retainpdf/ask` (`frontend/packages/ask/scripts/openui-spec.mjs`).
The frontend test will regenerate the documentation and compare it to the previous version. If the component library is updated or removed components are changed without regenerating the documentation, the test will fail.

## Backend responsibilities

### Two tools

| Tool | Parameters | Returns |
|---|---|---|
| `openui_spec` | `sections: string[]` (the `id` from the `sections` list; returns a message if an ID is not recognized) | Concatenation of the `text` for the specified sections. |
| `openui_check` | `program: string` (OpenUI Lang code within the code block, without the fence). | Returns "OK" if valid. If there are errors, returns `code`, `statementId`, and `message` (from the parser's `meta.errors`). |

`openui_check` must run a JavaScript parser: The backend already runs Node (`retainpdf2doc`, pi-agent). Use a small Node script to load
`@openuidev/lang-core` and `ask-openui-library.v1.json` and run `createParser(schema, "Col").parse(program).meta.errors`.
(Example: If you misspell `Titel(...)` or use a removed component like `Image(...)`, it will return `unknown-component` with a message including the list of available components so the model can correct it.)

### Integration with three agent types

| Agent | Where to put L0 | Where to put the two tools |
|---|---|---|
| Built-in `retainpdf` (Python, `backend/ask-agent`) | System prompt (after `ask_system.txt`, fixed and cached). | Alongside `read_pages`, etc. `openui_check` runs a Node script. |
| Built-in `retainpdf-pi` (`backend/pi-agent`) | Same as above (system prompt provided by the wrapper script). | Registered in the extension, importing `lang-core` directly. |
| Local Claude Code, Codex, pi, etc. | Added to the `retainpdf mcp` in `session/new`. | The same MCP includes these two tools. |

The frontend **will no longer** add the documentation to the beginning of the first question. The question window is only responsible for rendering.

### Other considerations

- Documentation files are only added, not modified: If changes are needed, create a `v2`. The `v1` version is kept for frontend updates.
- The backend packaging (independent backend source code package, Docker) must include the `contracts/openui/` files and `lang-core`.
- Limit the number of tools to prevent abuse: The backend will determine whether these two tools count towards the existing limit on the number of tools per round.
- Testing: Verify that sections are retrieved correctly (both known and unknown IDs), that the checker works (with valid and invalid programs, incorrect component names, and usage of `Image`), and that telemetry environment variables are set correctly.

## Frontend responsibilities (question window package)

- Scripts for generating and comparing the files in `contracts/openui/`.
- The code block for ````openui-lang```` is rendered using the renderer (`@openuidev/react-lang`'s `Renderer` + removing the two specified components from the component library). Rendered as a separate, lazy-loaded element.
  Rendered in streaming mode as the code is received. Color scheme is determined by the background color of the question window. If rendering fails, the original text and a "Fix it" button are displayed.
- A demo agent response includes an interactive block.