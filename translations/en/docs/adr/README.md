> English translation of [docs/adr/README.md](../../../../../docs/adr/README.md). The Chinese original is authoritative.

# ADR Explanation

ADR stands for Architecture Decision Record, and it's used to document important architectural decisions.

Each ADR should address only four things:

- Context: What problem was encountered at the time?
- Decision: What solution was ultimately chosen?
- Consequences: What constraints and costs does this choice introduce?
- Alternatives: What alternatives were considered but not adopted?

Naming Convention:

```text
0001-use-document-v1-as-ir.md
0002-use-typst-for-overlay-rendering.md
0003-guard-python-boundaries-with-architecture-checks.md
0004-rendering-layer-boundaries.md
0005-shell-and-backends.md
```

ADRs are not a running log. Only decisions that will impact multi-person collaboration, module boundaries, or long-term maintenance costs should be documented.