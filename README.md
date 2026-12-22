# myStash

**A personal knowledge stash for your AI assistant.**
Stash away notes, facts and ideas about your work – your AI pulls them out whenever it needs context.
The more you put in, the better the AI understands you and your environment.

Works with Claude, GitHub Copilot, Gemini, Google Antigravity, Cursor, Codex and other assistants that support MCP.

![myStash knowledge graph](docs/img/graph.png)
*The web view: every page of your stash and how it links together (fictional example).*

---

## The idea

Think of it as a **drawer where you stash your notes** – a cheat sheet you and your AI keep together, and your AI knows exactly where to look.

1. **You note things down** – just tell your assistant: *"write this to myStash"*.
   A decision, how something works in your company, a contact, a recurring problem and its fix, an idea for later.
2. **myStash files it** – as a short Markdown page in the right place, linked to related pages,
   with the date and where the information came from.
3. **The AI reaches into the stash when needed** – before answering, it looks up what you already know,
   so you don't have to explain the same context again.

Over time the stash becomes a map of *your* world: your projects, tools, processes, terms and preferences.
An assistant with this map gives answers that fit your situation instead of generic ones.

### Knowledge that stays current

A notebook only helps if it is up to date. The AI connects to myStash through **MCP** (Model Context Protocol),
and a small engine behind it keeps order:

- **Search first, then write** – new information is added to the existing page instead of creating a duplicate.
- **Changes, not copies** – when something changes, the old line is updated; every version is kept and can be restored.
- **Source and date** on every page, so you know how fresh and reliable a fact is.
- **Checks on every write** – required metadata, links between pages, no passwords or keys.
- **Regular health check** – broken links, orphaned or outdated pages are reported for tidying up.
- **You stay in control** – the assistant shows what it wants to write and saves it only after you agree.

### What it looks like

> **You:** *Write to myStash: expense reports are due by the 5th of each month and are approved by the team lead.*
>
> **AI:** *I found the page "Expenses" – I'll add a "Deadlines" section with this rule (source: you, 22 Dec 2026). OK?*
>
> **You:** *Yes.*
>
> … a week later, in another tool …
>
> **You:** *I need to submit my expenses for December – anything I should know?*
>
> **AI:** *According to your stash: by 5 January, approved by your team lead.*

The stash itself is just a folder of text files that you own:

```markdown
---
type: howto
summary: How expense reports work – deadline, approval, where to submit.
source: user, 2026-12-22
---
# Expenses
## Deadlines
- Expense reports are due by the **5th** of each month; approved by the team lead. See [[approvals]]
```

**Typical things to stash:** how processes work (approvals, onboarding, releases), decisions and their reasons,
how-tos for your tools, problems and their fixes, project context, terms and abbreviations, ideas for later.
Not for: passwords, secrets or sensitive personal data.

You can also browse the stash yourself – in a web view with search and an interactive graph of how topics connect
(http://127.0.0.1:8080), or by opening the folder in [Obsidian](https://obsidian.md).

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
5. **Install extras?** Yes, if Node.js 20+ is available – builds the nicer website (Quartz) and connects
   the smarter search [qmd](https://github.com/tobi/qmd) if it is installed; otherwise it prints the one command to install it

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

More detail – what is installed where and what happens on each write and read: [docs/how-it-works.md](docs/how-it-works.md).

## Update

```sh
mystash update      # download the latest version, refresh skills and restart the service
mystash --version   # version + git commit
```
Then reload the tools in your assistant (Antigravity: *Manage MCP servers → Refresh*, others: restart).
Your notes and settings stay. Or just ask your assistant: *"Update myStash – follow docs/updating.md in its repo."*
Details, Windows, teams and rollback: [docs/updating.md](docs/updating.md).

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
mystash install --join http://stash.example.com:8800 --token <token>   # each teammate
```
See [docs/team-setup.md](docs/team-setup.md) (HTTPS, backups).

## Documentation

[How it works](docs/how-it-works.md) · [Updating](docs/updating.md) · [Architecture](docs/architecture.md) · [Content model & rules](docs/content-model.md) ·
[MCP tools](docs/mcp-tools.md) · [REST API](docs/rest-api.md) · [Configuration](docs/configuration.md) ·
[Troubleshooting](docs/troubleshooting.md) · [Česky](README.cs.md)

Inspired by Andrej Karpathy's idea of an LLM-maintained knowledge base: the AI maintains the knowledge base, humans read, review and approve.

## Support the project

myStash is free and MIT-licensed. If it saves you time, consider
**[sponsoring on GitHub](https://github.com/sponsors/razzyrip)** or sending a contribution by
**[bank transfer – QR code](docs/support.md)** (CZK and EUR) – it pays for new integrations, fixes and support.
Thank you! 💛

<img src="docs/img/qr-platba-czk.png" width="130" alt="QR Platba CZK"> <img src="docs/img/qr-sepa-eur.png" width="130" alt="EPC QR EUR">

## Author

Created by **Libor Ripper** – [liborripper.cz](https://liborripper.cz).

## License

[MIT](LICENSE). Bundled third-party code: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
