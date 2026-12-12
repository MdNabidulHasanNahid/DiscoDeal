"""Creates your .env file: asks for the MySQL password and makes a random SECRET_KEY for you.
Run by setup.bat, or manually:  python scripts/make_env.py"""
import getpass
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV, EXAMPLE = ROOT / ".env", ROOT / ".env.example"


def quote(value: str) -> str:
    """Wrap in double quotes so characters like # or $ in a password are kept as typed."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def build(example_text: str, db_password: str, secret_key: str) -> str:
    lines = []
    for line in example_text.splitlines():
        if line.startswith("DB_PASSWORD="):
            line = "DB_PASSWORD=" + quote(db_password)
        elif line.startswith("SECRET_KEY="):
            line = "SECRET_KEY=" + secret_key
        lines.append(line)
    return "\n".join(lines) + "\n"


def main() -> int:
    if ENV.exists():
        print(".env already exists - leaving it unchanged. Delete it first if you want to start over.")
        return 0
    password = getpass.getpass("Enter your MySQL root password (typing is hidden; leave empty if none): ")
    ENV.write_text(build(EXAMPLE.read_text(encoding="utf-8"), password, secrets.token_urlsafe(48)), encoding="utf-8")
    print("Created .env with a new random SECRET_KEY.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
