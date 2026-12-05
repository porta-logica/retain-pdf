> English translation of [docs/ops/planning/plugin-architecture/20261121-能装的功能插件.md](../../../../../../docs/ops/planning/plugin-architecture/20261121-能装的功能插件.md). The Chinese original is authoritative.

# Functionality Plugins

2026-11-21. Users mentioned the need for features like note-taking, reference management, and highlighting, and "a plugin system is quite important." When asked about the type of plugin, the user selected:

**Functionality plugins that can be installed and uninstalled** (like Obsidian or Zotero plugins).

## Relationship to Previous Decisions

- [Backend Plugin Architecture Overview](20261112-Backend-Pluginization-Overall-Plan.md) (11-12) focuses on **internally replaceable capabilities** (OCR, translation, rendering, export formats - listed in a manifest), and explicitly states "no runtime installation/uninstallation, no plugin marketplace." This document builds upon that foundation (P1a and P1b have been merged).  **The "no runtime installation/uninstallation" rule is relaxed for functionality plugins**, while the internal capabilities remain unchanged (the built-in OCR service remains compiled and assembled at startup).
- The frontend [Feature Registry](../frontend-migration/20261112-Feature-Registry.md) (11-12) previously stated "not a full plugin system, its benefits are realized when external developers add features and users enable/disable them." It also included a fallback: "if plugins are truly needed, bring the entries from the registry and register them at runtime." Now, these conditions are met, and the registry serves as the place to add elements to the interface. The frontend portion will be handled by the frontend team, while this document focuses on what the backend needs to provide and how to interface with the frontend.

## Three Layers

| Layer | Description | Who writes it | Runs on |
|---|---|---|---|
| 1. Internal Capabilities | OCR services, translation protocols, rendering engines, export formats, etc. (listed in a manifest) | Us | Compiled into the backend / pipeline |
| 2. External Program | An independent program reads input and writes output via a JSON protocol (P7 of the 11-12 plan; command-line OCR services already work this way) | Us or others | Backend-launched subprocess |
| 3. **Functionality Plugins** | Adds panels, buttons, and commands to reading pages and the library; stores its own data; performs actions on "importing a book," "translation complete," or "highlighting a line" | Others | Frontend (web/desktop), interacting with the backend via interfaces; can include a Layer 2 program |

Functionality plugins are the installable and uninstallable units: one plugin = one folder (manifest + frontend code + optional Layer 2 program).

## Plugin Manifest `retainpdf-plugin.json`

```json
{
  "id": "com.example.citation-cards",
  "name": "Citation Cards",
  "version": "0.3.0",
  "api": 1,
  "permissions": ["library.read", "notes.write", "annotations.read"],
  "contributes": {
    "reader.panels": [{ "id": "cards", "title": "Citation Cards", "entry": "dist/panel.js" }],
    "library.commands": [{ "id": "export-cards", "title": "Export Citation Cards" }],
    "settings.sections": [{ "id": "main", "entry": "dist/settings.js" }],
    "item_types": [{ "id": "card", "title": "Card" }],
    "events": ["item.created", "annotation.created", "job.finished"],
    "data": { "sync": true }
  },
  "backend": { "command": ["bin/cards-helper"], "protocol": "retainpdf-process/1" }
}
```

- The format is defined by a JSON Schema in the `contracts/` directory. The plugin is validated upon installation, and any errors are reported.
- `api` is the major version of the plugin interface. The backend only installs versions it recognizes and rejects unrecognized versions, explaining the reason.
- The items in `contributes` correspond to the different sections in the frontend registry (settings sections, book details tabs, reading page panels, library commands, etc.). The frontend determines which sections are open, and the manifest schema is updated accordingly.

## Permissions: The Backend is in Charge

The frontend code of a plugin runs in a sandbox (iframe / Worker, determined by the frontend), but **cannot rely solely on the frontend for security**: all plugin actions go through the backend, which enforces permissions.

- When installing a plugin, the required permissions are listed, and the user must agree before installation.  These permissions can be viewed and revoked in the settings.
- Each enabled plugin has **its own access token**, which only grants the permissions it has been assigned. The backend already knows which users have access to each interface (using `public`/`signed`/`admin`/`closed`), and a new column will be added to indicate which permissions a plugin requires. Plugins are not allowed to call interfaces that are not registered in this way.
- Permissions are categorized as "read what / write what / paid services / access to the outside world."

| Permission | What it can do |
|---|---|
| `library.read` | Read book metadata, file information, folders, tags |
| `library.write` | Modify book metadata, tags, folders |
| `notes.read` / `notes.write` | Read/write notes |
| `annotations.read` / `annotations.write` | Read/write highlights and annotations |
| `files.read` | Read the content of original PDF files, translations, and rendering results |
| `jobs.read` | View tasks and progress |
| `jobs.create` | Initiate translations ( **costs the user money**, with a separate prompt) |
| `network` | Allow the plugin's frontend code to access the internet (not allowed by default in the sandbox) |
| `process` | Launch the Layer 2 program provided by the plugin ( **can do anything**, prominently displayed during installation, recommended only for trusted programs) |

- Plugin data (`plugin_data`) does not require permissions: it can only read and write data associated with its own plugin.

## What the Backend Needs to Provide

1. **Plugin Registry**: A database table `plugins` (ID, version, enabled, granted permissions, installation time, source); plugin files are stored in the data directory `plugins/<ID>/`; interfaces: list, install/uninstall from a local folder or archive, enable/disable, uninstall (optionally with data deletion), read manifest.
2. **Permission Checking**: Based on the plugin's token and permissions (see above).
3. **Item Interfaces**: CRUD operations for books, files, notes, highlights, tags, and folders - originally intended for the frontend (5a-5e of the [Book Item Model](../database-redesign/20261121-Library%20Entry%20Model.md), but plugins will use the same system.
4. **Plugin Data Interface**: Read and write `plugin_data` (by plugin, by item, by key).
5. **Events**: Allow plugins to subscribe to changes in the library and tasks. The library will have a **change stream** (`item.created/updated/deleted`, `annotation.created`, etc., with an index for resuming after disconnection). The task system will continue to use the existing progress events. **Events are for notification only, not interception**: plugins cannot block or modify core processes (import, translation, export); for capabilities like "modifying export results," a separate extension point will be created in Layer 1 (export format).
6. **Protocol for Layer 2 Programs** (P7 of the 11-12 plan): Backend-launched programs associated with plugins communicate via a JSON protocol and are shut down in a specific order.

Not implemented: Plugins cannot directly execute SQL queries, plugins cannot modify data from other plugins, plugins cannot block core processes, and plugins cannot be installed per user (multi-user support is frozen, plugins are installed per machine).

## Steps

The backend development for the plugin system depends on the completion of the book item model (5a and 5b), as plugins will read and write to these items. Development can proceed in parallel with 5c.

| Step | Task | Frontend Collaboration |
|---|---|---|
| Q0 | This document + manifest schema draft | Frontend reviews the list of available sections |
| Q1 | Plugin registry: `plugins` table, install/uninstall/enable/disable interfaces, manifest validation | Required (plugin management page in settings) |
| Q2 | Plugin tokens and permissions: add a "plugin permissions" column to the interface registry, implement access control | Required (sandbox and token passing) |
| Q3 | Plugin data interface (`plugin_data`) | Minimal |
| Q4 | Library change stream + plugin subscriptions | Required |
| Q5 | Layer 2 program protocol (P7) | Not required |
| Q6 | A sample plugin (e.g., "export highlights to Markdown notes"), install, use, uninstall, and data synchronization | Required |

## Decisions to be Made

1. **Plugin Language**: The frontend portion must be written in JS/TS; the attached program can be written in any language (following the protocol). Should we also support WASM, a backend plugin that doesn't require a runtime environment and can be sandboxed?  This will be evaluated at Q5, based on demand.
2. **Installation Source**: Initially, only local folders/archives will be supported; plugin marketplaces, signing, and automatic updates will be considered later.
3. **Custom Item Types**: Should plugins be allowed to add their own item types?  The manifest includes a `item_types` section ( `plugin:<ID>/<type>`), and this will be decided during Q3.