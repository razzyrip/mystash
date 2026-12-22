---
type: overview
status: verified
summary: What myStash is, how it works and where to find its documentation – start here.
aliases: [mystash, about mystash, mystash docs, documentation, help]
tags: [mystash, docs]
source: myStash documentation (managed – refreshed by `mystash update`)
---
# myStash – documentation

> Pages in `shared/mystash/` are managed by myStash: `mystash update` refreshes them, so do not edit them –
> put your own notes elsewhere and link here.

## What is myStash

A **personal knowledge stash for your AI assistant**. You stash away notes, facts, decisions and solved
problems about your work; your AI pulls them out whenever it needs context. The more you put in, the better
the assistant understands you and your environment.

- **Plain Markdown files** on your computer (`~/myStash/content`) – readable, portable, works with Obsidian.
- **One small background service** (the hub) checks every change, keeps every version and serves this web view.
- **Any AI assistant with MCP** – Claude, GitHub Copilot, Gemini, Antigravity, Cursor, Codex, OpenCode… –
  reads and writes through the same tools, with your approval.

## How it works

```
 You ──chat──► AI assistant ──MCP──► myStash hub (127.0.0.1:8800)
                                       ├─ checks the change (rules, duplicates, secrets, conflicts)
                                       ├─ saves Markdown to content/ + log.md
                                       ├─ snapshot to history.git (undo)
                                       └─ refreshes search and this web view (127.0.0.1:8080)
```

1. **Capture** – "write this to myStash": the assistant searches first, shows the proposed change, writes after your OK.
2. **Look up** – "what do we know about…?": the assistant searches, reads only the section it needs.
3. **Maintain** – "tidy up my stash": broken links, duplicates and missing summaries fixed in small batches.

## Documentation

| Page | What |
|---|---|
| [[shared/mystash/mcp-tools]] | every MCP tool – arguments and what it does |
| [[shared/mystash/connect-mcp]] | connecting an AI assistant by hand (stdio, HTTP, REST) |
| [[shared/mystash/team-tokens]] | team stash: hosting, joining, access tokens |
| [[shared/mystash/stack]] | what myStash is built on |
| [[shared/mystash/updating]] | updating myStash and the MCP connection |
| [[AGENTS]] | rules of this stash – page types, write rules, style |
| [[projects/hello-world/index]] | reference project – the first "Hello World" note |

## Everyday commands

```sh
mystash status      # running? where? autostart?
mystash doctor      # check everything, explain how to fix problems
mystash update      # latest version + refresh skills, docs and the service
mystash logs        # what the hub did
mystash uninstall   # disconnect assistants + remove autostart (your notes stay)
```

More: https://github.com/razzyrip/mystash
