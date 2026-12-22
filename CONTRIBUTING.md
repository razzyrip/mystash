# Contributing

Thanks for helping! Issues and pull requests are welcome.

```sh
git clone https://github.com/razzyrip/mystash && cd mystash
uv venv && uv pip install -e ".[test]"
.venv/bin/python -m pytest -q
MYSTASH_HOME=/tmp/stash-dev .venv/bin/mystash init --demo && MYSTASH_HOME=/tmp/stash-dev .venv/bin/mystash up
```

- Keep functions small, add a test for new behaviour, keep user-facing messages short and actionable.
- New MCP tool = thin wrapper over `Hub` in `mcp_tools.py` + REST route in `main.py` + `TOOLS_HINT` + docs/mcp-tools.md.
- New AI client = one `Client(...)` entry in `clients.py` + a row in docs/clients.md + note texts in `i18n.py`.
- Installer texts live in `i18n.py` (English + Czech; other languages welcome).
- Never test the installer against your real home directory – see `tests/test_install.py` for the fake-home fixture.
