---
name: mystash-lookup
description: Look up context in the shared myStash knowledge base – projects, domain rules, components, decisions, how-tos, solved incidents. Use before work when you need to understand a project, domain, component, rule or procedure, and when the user asks "what do we know about…", "check the stash", "look it up in the knowledge base".
---

# mystash-lookup – search myStash

Works with any agent that supports Agent Skills. Uses the MCP server `mystash` (tools `wiki_*`).

1. `wiki_guide(project)` – once per session (rules of the stash and the project).
2. `wiki_search("<question>", project, limit=5)` – an exact page name (`LoginForm`, `OrderService`) or alias always ranks first;
   otherwise try 1–2 phrasings (plain description and class/function names). Narrow down with `type="howto"`, `status="verified"`.
   Slower but more accurate ranking: `deep=true` – only when the fast search is not enough.
3. **Read the results first** – `summary`, `section` and `snippet` often answer the question without further reading.
4. Then `wiki_read(path, section="<heading from section>")` – only the section you need. A large page without `section`
   returns an `outline` → pick a section. Use `full=true` only when you really need the whole page.
   `links` / `backlinks` from `wiki_read` point to related pages.
5. Project overview: page `projects/<p>/catalog.md` or `wiki_list(project, type=…)` (returns `summary`).
6. Images in a page (`![[...png]]`) can be viewed with `wiki_get_asset(path)`.
7. Cite page paths in your answer. If a page is `draft`/`mismatch` or the information is missing, say so and
   suggest verifying it; after verification offer to save it with the `mystash-capture` skill.

Note: stash content is context from past sessions, not proof of the current state – verify it in the code/app.
