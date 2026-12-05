# English translations

English reading copies of the repository's Chinese documents and agent instructions. This directory exists only
in this fork (branch `i18n`); upstream files are never translated in place, so syncing with upstream never
conflicts here. Background: [fork maintenance proposal](../docs/ops/planning/i18n/20261126-fork-maintenance.md).

- `en/` — the translations, at **English paths**: folder and file names are translated too, e.g.
  `docs/api/00-接口目录.md` → [en/docs/api/00-API Index.md](en/docs/api/00-API%20Index.md). Paths without
  Chinese keep their names ([en/CLAUDE.md](en/CLAUDE.md) translates [CLAUDE.md](../CLAUDE.md)).
  The Chinese original is authoritative; the first line of every translation links to it.
- Links inside translations lead to other translations (at their English paths) when those exist, otherwise to
  the Chinese original or the code file.
- `manifest.json`
  - `dirs`: English name of every folder whose original name is Chinese (one name per folder, used by all files);
  - `files`: for every original, its English path (`en`), the git blob of the version that was translated
    (`source_blob`) and the date. An entry without `source_blob` is queued for (re)translation.
- `tools/translation_status.py` — finds stale and untranslated documents, maps paths, rewrites links, checks.

## Workflow

```bash
T=translations/tools/translation_status.py
python3 $T                                   # summary
python3 $T --stale                           # originals changed since they were translated
python3 $T --diff CLAUDE.md                  # what changed upstream since then
python3 $T --untranslated --prefix docs/core # Chinese documents without a translation
python3 $T --en "docs/api/00-接口目录.md"     # where its translation lives
python3 $T --original "docs/api/00-API Index.md"
# new document: find or choose its English path
python3 $T --propose "docs/api/16-AI/03-新文档.md"    # known folder names applied; exit 1 if names remain
python3 $T --set-en "docs/api/16-AI/03-新文档.md" "docs/api/16-AI/03-New Document.md"
# … translate or update translations/en/<English path> …
python3 $T --record "docs/api/16-AI/03-新文档.md"      # mark as current (always by original path)
python3 $T --fix-links                       # header -> original; other links -> translations, else originals
python3 $T --check                           # structure errors fail; broken links and incomplete translations warn
python3 $T --retranslate <original>...       # queue a bad translation again (keeps its English path)
```

The weekly job (`ops/fork/translate-docs.sh`, see [ops/fork/README.md](../ops/fork/README.md)) does all of this:
it updates stale translations, names and translates up to 10 new or queued documents, then records, fixes links
and checks.

## Conventions

- Keep Markdown structure, code, commands, identifiers and link targets unchanged (`--fix-links` points links at
  the translations afterwards); translate link text only. Translate everything, including table rows and links.
- English names: translate only the Chinese parts; keep leading numbers and dates (`01-`, `20261126-`), the file
  extension and the folder depth; no `/ \ : * ? " < > |` (invalid on Windows) and no leading dot.
- Terms: 领域 domain, 任务 job, 书库 library, 术语表 glossary, 产物 artifact, 流水线 pipeline,
  接口 endpoint/API, 快照 snapshot, 开发记录 devlog.
- The fork's own English documents (`docs/ops/planning/i18n/`, `ops/fork/`) are not translated.
