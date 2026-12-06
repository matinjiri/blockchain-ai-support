"""Generate local-only Langfuse settings without printing credentials."""
from pathlib import Path
from secrets import token_hex

PROJECT = Path(__file__).resolve().parents[1]
RUNTIME = PROJECT / ".m4"
ENV_FILE = RUNTIME / ".env"
HOST = "http://127.0.0.1:13104"
PROJECT_ID = "m4-blockchain"


def setup_env(path=ENV_FILE):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return
    values = {f"M4_{name}": token_hex(32) for name in (
        "POSTGRES_PASSWORD", "REDIS_PASSWORD", "OBJECT_PASSWORD", "CLICKHOUSE_PASSWORD",
        "SALT", "ENCRYPTION_KEY", "NEXTAUTH_SECRET", "ADMIN_PASSWORD",
    )}
    values.update(M4_PUBLIC_KEY=f"pk-lf-{token_hex(16)}", M4_SECRET_KEY=f"sk-lf-{token_hex(32)}")
    with path.open("x", encoding="utf-8", newline="\n") as file:
        file.writelines(f"{key}={value}\n" for key, value in values.items())


def read_settings(path=ENV_FILE):
    return dict(line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("M4_"))


def local_host(settings):
    configured = settings.get("M4_PORT")
    if configured is None:
        return HOST
    if not configured.isascii() or not configured.isdecimal() or not 1024 <= int(configured) <= 65535:
        raise ValueError("M4_PORT must be a non-privileged TCP port")
    return f"http://127.0.0.1:{int(configured)}"


if __name__ == "__main__":
    setup_env()
    print(ENV_FILE)
