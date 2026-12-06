from pathlib import Path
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


if __name__ == "__main__":
    setup()
    print(SETTINGS)
