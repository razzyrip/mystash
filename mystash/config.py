"""Configuration from environment variables (everything has a sensible default)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def default_home() -> Path:
    return Path(_env("MYSTASH_HOME", str(Path.home() / "myStash"))).expanduser()


def load_env_file(home: Path | None = None) -> None:
    """Read <home>/mystash.env (KEY=VALUE lines written by `mystash install`/`setup`). Real env vars win."""
    f = (home or default_home()) / "mystash.env"
    if not f.is_file():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


@dataclass
class Settings:
    home: Path = field(default_factory=default_home)
    # Local-only by default. Bind to 0.0.0.0 only together with tokens (see docs/team-setup.md).
    host: str = field(default_factory=lambda: _env("MYSTASH_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(_env("MYSTASH_PORT", "8800")))
    web_port: int = field(default_factory=lambda: int(_env("MYSTASH_WEB_PORT", "8080")))
    # Extra Host headers accepted by /mcp when bound to loopback (comma separated, e.g. "mystash.local:8800").
    allowed_hosts: str = field(default_factory=lambda: _env("MYSTASH_ALLOWED_HOSTS", ""))
    qmd_bin: str = field(default_factory=lambda: _env("MYSTASH_QMD_BIN", "qmd"))
    qmd_port: int = field(default_factory=lambda: int(_env("MYSTASH_QMD_PORT", "8181")))
    qmd_url: str = field(default_factory=lambda: _env("MYSTASH_QMD_URL", f"http://localhost:{_env('MYSTASH_QMD_PORT', '8181')}"))
    qmd_collection: str = field(default_factory=lambda: _env("MYSTASH_QMD_COLLECTION", "mystash"))
    quartz_build_cmd: str = field(default_factory=lambda: _env("MYSTASH_QUARTZ_BUILD_CMD", ""))
    rebuild_delay_s: float = field(default_factory=lambda: float(_env("MYSTASH_REBUILD_DELAY", "15")))
    max_asset_mb: float = field(default_factory=lambda: float(_env("MYSTASH_MAX_ASSET_MB", "10")))
    snapshot_interval_s: int = field(default_factory=lambda: int(_env("MYSTASH_SNAPSHOT_INTERVAL", "900")))

    @property
    def content(self) -> Path:
        return self.home / "content"

    @property
    def public(self) -> Path:
        return self.home / "public"

    @property
    def history_dir(self) -> Path:
        return self.home / "history.git"

    @property
    def state_dir(self) -> Path:
        return self.home / "state"

    @property
    def tokens_file(self) -> Path:
        return self.home / "tokens.yaml"

    @property
    def quartz_dir(self) -> Path:
        return self.home / "quartz"

    @property
    def env_file(self) -> Path:
        return self.home / "mystash.env"

    @property
    def logs_dir(self) -> Path:
        return self.home / "logs"

    @property
    def url(self) -> str:
        host = "127.0.0.1" if self.host in ("0.0.0.0", "::") else self.host
        return f"http://{host}:{self.port}"

    @property
    def web_url(self) -> str:
        host = "127.0.0.1" if self.host in ("0.0.0.0", "::") else self.host
        return f"http://{host}:{self.web_port}"

    @property
    def is_local_only(self) -> bool:
        return self.host in LOOPBACK


load_env_file()
settings = Settings()
