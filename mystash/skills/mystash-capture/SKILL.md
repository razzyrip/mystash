---
name: mystash-capture
description: Save notes, facts, decisions, procedures, ideas and solved problems to the user's myStash – a personal knowledge stash that helps AI assistants understand the user and their environment. Use when the user says "write this to myStash", "save this to my stash", "put it in the stash", "remember this", "add to the knowledge base", "zapiš to do myStash", "ulož to do stashe", or when verified knowledge about the user's work comes up that the stash does not have yet.
---

# mystash-capture – save knowledge to myStash

Works in any project and with any agent that supports Agent Skills (Claude Code, GitHub Copilot, Gemini CLI, Antigravity…).
Uses the MCP server `mystash` (tools `stash_*`). If the `mystash` MCP server is not available, tell the user
(see the myStash README – connecting clients) and do not write the knowledge anywhere else.

## Workflow

1. **Extract the knowledge** from the conversation: what exactly holds, how we know it (source + date), which project.
   Do not invent – anything unverified gets `status: draft` or goes to *Open questions*.
2. **Load the rules**: `stash_guide(project)` (once per session is enough).
3. **Find the place**: `stash_search("<topic>", project)` (also try class names / aliases) → `stash_read(path, section=…)`
   for 1–3 candidates. **Prefer extending an existing page** over creating a new one. A new page only for a new topic,
   following `templates/page.md`. Write only new facts: bullets/tables, no intros, repetition or filler; source + date per fact.
4. 🙋 **Show a proposal** to the user – briefly:
   - where: `projects/<p>/.../Page.md` → section `## ...` (or a new page + where to link it from),
   - what: the exact text (Markdown, `[[links]]`),
   - why: one sentence (goes to `reason` → `log.md`).
5. **Write only after approval**:
   - extend: `stash_append_section(path, heading, text, reason)`,
   - new/rewritten page: `stash_write_page(path, content, reason, expected_version)`
     (for an existing page always pass `expected_version` from `stash_read`; on conflict re-read and merge).
   - a new page needs frontmatter `type` (allowed list in `stash_guide`), `status`, `summary` (1 sentence),
     `source`, recommended `aliases` (alternative names) and at least one `[[link]]` to an existing page in the body;
     the stash then lists it in the project's `catalog.md` automatically.
   - **rejected with "A similar page already exists"** → extend the suggested page (`stash_append_section`);
     use `allow_duplicate_reason` only when it is clearly a different topic and the user agrees.
   - `skipped` / `skipped_lines` on append = those lines are already in the stash – fine, do not repeat them.
   - `warnings` in the response (missing summary, big page…) → offer a fix.
6. **Screenshot** (a file on disk): upload via REST – do not waste tokens sending base64:
   ```bash
   curl -sf ${MYSTASH_TOKEN:+-H "Authorization: Bearer $MYSTASH_TOKEN"} \
     -F file=@/path/to/screen.png -F "description=<what the image shows>" \
     -F "page=projects/<p>/<folder>/<Page>.md" \
     "${MYSTASH_URL:-http://127.0.0.1:8800}/api/assets"
   ```
   Returns `embed` (`![[projects/...png]]`) → put it into the page in step 5. Small images can also go via `stash_upload_asset`.
7. Summarise for the user what was written where (path + web link
   `${MYSTASH_WEB_URL:-http://127.0.0.1:8080}/<path without .md>`).

## Rules
- Never write passwords, tokens or personal data (the stash rejects such writes).
- Do not delete other people's content; if you disagree with existing text, add a note / `finding`, do not overwrite it.
- Project rules (`projects/<p>/AGENTS.md`) take precedence over this skill.
