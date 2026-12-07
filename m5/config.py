from pathlib import Path
from os import environ
from secrets import token_hex, token_urlsafe

PROJECT = Path(__file__).resolve().parents[1]
RUNTIME = PROJECT / ".m5"
SETTINGS = RUNTIME / ".env"
DEFAULT_ADMIN_USERNAME = "admin"
WEB = "http://127.0.0.1:13005"
API = "http://127.0.0.1:18085"


def setup():
    RUNTIME.mkdir(exist_ok=True)
    if SETTINGS.exists():
        return
    with SETTINGS.open("x", encoding="ascii", newline="\n") as f:
        f.write(f"M5_DATABASE_PASSWORD={token_hex(24)}\n")
        f.write(f"M5_ADMIN_USERNAME={DEFAULT_ADMIN_USERNAME}\n")
        f.write(f"M5_ADMIN_PASSWORD={token_urlsafe(24)}\n")
        f.write(f"M5_SESSION_KEY={token_hex(32)}\n")


def settings():
    values = dict(line.split("=", 1) for line in SETTINGS.read_text(encoding="ascii").splitlines() if line)
    values.setdefault("M5_ADMIN_USERNAME", DEFAULT_ADMIN_USERNAME)
    return values


def agent_mode(values):
    mode = environ.get("M5_AGENT_MODE", values.get("M5_AGENT_MODE", "legacy"))
    if mode not in {"legacy", "m61", "m62", "m7", "m71"}:
        raise ValueError("M5_AGENT_MODE must be legacy, m61, m62, m7, or m71")
    return mode


def agent_debug(values):
    return environ.get("M7_DEBUG", values.get("M7_DEBUG", "0")) == "1"


def agent_model(values):
    return environ.get("M7_MODEL", values.get("M7_MODEL"))


if __name__ == "__main__":
    setup()
    print(SETTINGS)
