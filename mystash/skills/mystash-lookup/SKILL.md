---
name: mystash-lookup
description: Look things up in the user's myStash – their personal knowledge stash about projects, processes, tools, decisions, terms, preferences and solved problems. Use whenever an answer depends on the user's own context or environment (their company, projects, tools, conventions), before starting such work, and when the user says "check myStash", "what do we know about…", "look it up in my stash", "podívej se do myStash", "co víme o…".
---

# mystash-lookup – search myStash

Works with any agent that supports Agent Skills. Uses the MCP server `mystash` (tools `stash_*`).

1. `stash_guide(project)` – once per session (rules of the stash and the project).
2. `stash_search("<question>", project, limit=5)` – an exact page name (`LoginForm`, `OrderService`) or alias always ranks first;
   otherwise try 1–2 phrasings (plain description and class/function names). Narrow down with `type="howto"`, `status="verified"`.
   Slower but more accurate ranking: `deep=true` – only when the fast search is not enough.
3. **Read the results first** – `summary`, `section` and `snippet` often answer the question without further reading.
4. Then `stash_read(path, section="<heading from section>")` – only the section you need. A large page without `section`
   returns an `outline` → pick a section. Use `full=true` only when you really need the whole page.
   `links` / `backlinks` from `stash_read` point to related pages.
5. Project overview: page `projects/<p>/catalog.md` or `stash_list(project, type=…)` (returns `summary`).
6. Images in a page (`![[...png]]`) can be viewed with `stash_get_asset(path)`.
7. Cite page paths in your answer. If a page is `draft`/`mismatch` or the information is missing, say so and
   suggest verifying it; after verification offer to save it with the `mystash-capture` skill.

Note: stash content is context from past sessions, not proof of the current state – verify it in the code/app.
