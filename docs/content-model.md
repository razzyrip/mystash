# Content model

A stash is a folder of Markdown pages linked with `[[wikilinks]]` (Obsidian syntax).

```
content/
├── AGENTS.md              global rules – returned to every assistant by wiki_guide
├── index.md               entry page
├── log.md                 change log (who, when, why) – written by the hub
├── shared/                knowledge used across projects (glossary, conventions…)
├── projects/<project>/    one folder per project: AGENTS.md, index.md, log.md, catalog.md (generated)
│   └── attachments/       images of the project
├── templates/             page templates
├── _health.md             generated health report (`mystash health`)
└── .mystash/              config.yaml (rules), bench.yaml (search tests), assets.json (image descriptions)
```

## A page

```markdown
---
type: incident
status: verified
summary: Card payments timed out for 20 minutes because the provider rotated its TLS certificate.
source: postmortem 2026-11-14, Alice
aliases: [payment timeout, card timeout]
tags: [payments]
---
# Payment timeout (2026-11)

## Symptom
…
Related: [[checkout]] · [[CartService]]
```

| Field | Required for new pages | Meaning |
|---|---|---|
| `type` | ✔ | one of the allowed types (see `wiki_guide`, configurable) |
| `summary` | ✔ (10–300 chars) | one sentence – shown in search results, so agents often need nothing else |
| `source` | ✔ | where the knowledge comes from (code, ticket, person + date) |
| `status` | recommended | `draft` → `verified` / `confirmed` (by a human); `mismatch`, `obsolete` (hidden from search) |
| `aliases` | recommended | other names, also in other languages – exact alias match ranks first |
| `tags`, `title` | optional | |
| `updated`, `updated_by` | – | set by the hub on every write |

## Rules the hub enforces

| Rule | What happens |
|---|---|
| new page has `type`, `summary`, `source` | otherwise rejected with the list of what is missing |
| new page links to at least one existing page | otherwise rejected – no orphans |
| a similar page exists (same name/alias, similar name, ~2/3 same text) | rejected with the page to extend instead; override with `allow_duplicate_reason` (logged) |
| append is at most 4000 chars; lines already in the section are skipped | |
| content looks like a password / key / token | rejected |
| path in `blocked_dirs` or type in `blocked_types` | rejected with your `blocked_hint` |

Existing pages can always be updated (warnings instead of errors), so you can clean up gradually.
`mystash health` / `wiki_lint` list everything worth fixing.

## Projects

Create `projects/<name>/` with `AGENTS.md` (project rules – e.g. "only verified facts", naming), `index.md` and
`log.md` – or just ask your assistant: *"create a project `billing` in my stash"*. `wiki_search(project=…)`
then searches that project (plus shared pages). `mystash init --demo` adds a small example project.

## Editing by hand

You can edit the files directly (Obsidian, VS Code). The hub notices changes within seconds and the next
snapshot records them. When an assistant updates a page you changed meanwhile, the version check stops it from
overwriting your edit.
