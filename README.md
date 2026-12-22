# myStash

**A notebook your AI assistant keeps for you.**
Tell your assistant *"remember this"* – and next week, in any AI tool, ask *"what do we know about…?"*.
myStash stores the answers as plain text files on **your** computer, linked together like a personal Wikipedia.

Works with Claude, GitHub Copilot, Gemini, Google Antigravity, Cursor, Codex and other AI assistants (via MCP).

---

## What is it good for?

Every day you learn things that are hard to find again: how a process works, what was agreed with a supplier,
which form to use, why something failed last time. They end up scattered in e-mails, chats and your head.
AI assistants are great at helping – but **they forget everything when the chat ends**.

myStash is the missing memory:

| Without myStash | With myStash |
|---|---|
| You explain the same context to the AI again and again | The AI looks it up in your stash itself |
| Knowledge is in e-mails, chats, sticky notes | One searchable place, organised by the AI |
| Notes go stale or get duplicated | The AI adds to existing pages, never duplicates, keeps the date and source |
| Notes are locked in one app | Plain Markdown files – yours, readable anywhere (also in Obsidian) |

### An example week

**Monday** – after a call with a supplier you tell your assistant:

> *"Save to my stash: Office supplies from PaperCo – our contact is the sales desk, orders above 500 EUR
> need approval from Jana (finance), delivery takes 3 working days, invoices go to invoices@ourcompany.example."*

The assistant searches your stash first, then **shows you what it wants to write – and saves it only after you say yes**:

```markdown
---
type: howto
summary: How to order office supplies from PaperCo – approval limit, delivery time, invoicing.
source: call with PaperCo, 2026-12-21
---
# Ordering office supplies (PaperCo)
- Orders above **500 EUR** need approval from Jana (finance) – see [[expense-approval]]
- Delivery: 3 working days
- Invoices: invoices@ourcompany.example
```

**Thursday** – a colleague asks you about it. You ask your assistant (could be a different one):

> *"How do we order paper and who approves it? Check my stash."*

→ *"From PaperCo. Orders above 500 EUR need Jana's approval; delivery takes 3 working days. (Source: call on 21 Dec.)"*

**Next month** the limit changes to 700 EUR. You say *"update it in my stash"* – the assistant edits that one line,
records who changed it and when, and the old version can always be restored.

### More ideas
- **Processes:** expense reports, vacation requests, invoice approval, onboarding steps.
- **Agreements and decisions:** what was decided in which meeting and why.
- **How-tos for your tools:** "how do I export the monthly report from the CRM".
- **Problems and fixes:** "the printer on floor 2 needs…", "VPN stops working when…".
- **Projects:** status, contacts, deadlines, open questions – one page per topic, linked together.

You can browse everything in a web page with an interactive **graph** of how topics connect
(http://127.0.0.1:8080), or open the folder in [Obsidian](https://obsidian.md).

---

## Install (about a minute)

**macOS / Linux** – in the Terminal:
```sh
curl -LsSf https://raw.githubusercontent.com/razzyrip/mystash/main/install.sh | sh
```
**Windows** – in PowerShell:
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/razzyrip/mystash/main/install.ps1 | iex"
```
From a clone (also for private forks): `git clone https://github.com/razzyrip/mystash && sh mystash/install.sh`

A short guide asks five questions – **just press Enter** to accept the recommended answers:

1. **How will you use it?** Just me · Host for my team · Join a team stash
2. **Where should your knowledge live?** `~/myStash`
3. **Which AI assistants should get access?** – the ones found on your computer are pre-selected
4. **Start automatically with the computer?** Yes
5. **Install extras (smarter search + website)?** Yes, if Node.js is available

No admin rights, no Docker, no Python knowledge needed. Settings of your AI tools are backed up before any change.
The guide speaks English or Czech, depending on your system language.

### …or let your AI assistant install it

Paste this into your assistant (Antigravity, Claude Code, Copilot, Gemini CLI…):

> *Install myStash from https://github.com/razzyrip/mystash for me – follow the section "For AI agents" in its README.*

<details>
<summary><b>For AI agents: how to install myStash for the user</b></summary>

1. **Ask the user** (one message, offer the defaults):
   - which AI assistants to connect – default: the one you are running in. Keys: `claude-code`, `claude-desktop`,
     `copilot-cli`, `vscode`, `jetbrains`, `gemini-cli`, `antigravity`, `cursor`, `windsurf`, `opencode`, `codex`;
   - folder for the knowledge – default `~/myStash`;
   - start automatically with the computer – default yes;
   - extras (better search + website, need Node.js 20+, take a few minutes) – default yes if `node --version` ≥ 20.
2. **Never run the interactive guide** – you cannot answer its questions. Always pass `--yes` and the choices:
   ```sh
   # macOS / Linux (public repo)
   curl -LsSf https://raw.githubusercontent.com/razzyrip/mystash/main/install.sh | sh -s -- --yes --clients antigravity
   # if raw.githubusercontent.com is not reachable (private fork, proxy): clone and run
   git clone https://github.com/razzyrip/mystash ~/.cache/mystash-src && sh ~/.cache/mystash-src/install.sh --yes --clients antigravity
   ```
   ```powershell
   # Windows
   git clone https://github.com/razzyrip/mystash $env:TEMP\mystash-src; & $env:TEMP\mystash-src\install.ps1 --yes --clients antigravity
   ```
   Other options: `--home <folder>`, `--no-autostart`, `--no-extras`, `--join <url> --token <token>` (team stash).
3. **Verify:** `mystash doctor` must show the hub running and the chosen assistants connected.
   If `mystash` is not found, use `~/.local/bin/mystash` (a new terminal fixes the PATH).
4. **Tell the user** that the assistant has to reload its tools (you cannot do that for yourself):
   restart it, or in Antigravity *Manage MCP servers → Refresh*. Then suggest a first try:
   *"Save to my stash: …"* and *"What do we know about …? Check my stash."*
5. Do not edit other MCP servers or settings yourself – the installer only adds the `mystash` entry and keeps backups.
   To undo everything: `mystash uninstall`.

</details>

---

## How it works

```
 You ──chat──► your AI assistant ──MCP──► myStash (runs quietly on your computer)
                                            ├─ checks every change (no duplicates, no passwords, source + date)
                                            ├─ saves it as Markdown in ~/myStash/content
                                            ├─ keeps every version (undo any change)
                                            └─ web view with search and graph: http://127.0.0.1:8080
```

- **Your files, your computer.** Nothing is uploaded by myStash. Note: when your assistant *reads* a page,
  that text is sent to your AI provider like any other chat message – so don't store passwords or highly
  sensitive personal data (myStash also rejects things that look like passwords or keys).
- **The assistant asks before writing.** The installed skills (`mystash-capture`, `mystash-lookup`,
  `mystash-gardener`) teach it to search first, prefer updating an existing page and show you the change.
- **Always available.** myStash starts with your computer and restarts itself after a crash. If it is not
  running, your assistant starts it automatically (~2 s).

```sh
mystash status      # running? where? autostart?
mystash doctor      # check everything and explain how to fix problems
mystash stop | start | restart | logs
mystash uninstall   # disconnect assistants + remove autostart (your notes stay)
```

## Supported AI assistants

| Assistant | Set up automatically | Skills |
|---|---|---|
| Claude Code | ✔ | `~/.claude/skills` |
| Claude Desktop | ✔ | – |
| GitHub Copilot CLI | ✔ | `~/.copilot/skills` |
| GitHub Copilot in VS Code | ✔ | – |
| GitHub Copilot in JetBrains IDEs | ✔ | – |
| Gemini CLI | ✔ | `~/.agents/skills` |
| Google Antigravity (app, IDE, CLI) | ✔ | `~/.agents/skills` |
| Cursor · Windsurf · OpenCode · OpenAI Codex CLI | ✔ | `~/.agents/skills` where supported |
| Anything else with MCP | `mystash connect stdio` / `mystash connect http` | copy `mystash/skills/` |

Details and manual configuration: [docs/clients.md](docs/clients.md).

## For teams

One computer hosts the shared stash, everybody connects their assistants to it:
```sh
mystash install --server            # on the host: network mode, tokens on, prints your admin token
mystash add-token "Alice Smith"     # one token per person – the name goes into the change log
mystash install --join http://wiki.example.com:8800 --token <token>   # each teammate
```
See [docs/team-setup.md](docs/team-setup.md) (HTTPS, backups).

## Documentation

[Architecture](docs/architecture.md) · [Content model & rules](docs/content-model.md) ·
[MCP tools](docs/mcp-tools.md) · [REST API](docs/rest-api.md) · [Configuration](docs/configuration.md) ·
[Troubleshooting](docs/troubleshooting.md) · [Česky](README.cs.md)

Inspired by Andrej Karpathy's *LLM Wiki* idea: the AI maintains the knowledge base, humans read, review and approve.

## Support the project

myStash is free and MIT-licensed. If it saves you time, consider
**[sponsoring on GitHub](https://github.com/sponsors/razzyrip)** – it pays for new integrations, fixes and support.
Thank you! 💛

## License

[MIT](LICENSE). Bundled third-party code: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
