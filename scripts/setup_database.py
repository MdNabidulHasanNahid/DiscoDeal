"""Creates the DiscoDeal database: runs database/schema.sql, then database/seed.sql, using the
MySQL settings from your .env file. Use it instead of MySQL Workbench if you prefer.

    python scripts/setup_database.py            (asks before erasing an existing database)
    python scripts/setup_database.py --no-seed  (tables only, no sample data)
    python scripts/setup_database.py --yes      (do not ask)
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def split_sql(text: str) -> list[str]:
    """Splits a .sql file into statements at ';' (ignores ';' inside quotes and -- comments)."""
    statements, current, quote, i = [], [], None, 0
    while i < len(text):
        ch = text[i]
        if quote:
            current.append(ch)
            if ch == "\\" and i + 1 < len(text):
                current.append(text[i + 1]); i += 1
            elif ch == quote:
                if text[i + 1:i + 2] == quote:       # '' inside a string
                    current.append(quote); i += 1
                else:
                    quote = None
        elif ch in ("'", '"', "`"):
            quote = ch; current.append(ch)
        elif text.startswith("--", i):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        elif ch == ";":
            stmt = "".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
        else:
            current.append(ch)
        i += 1
    tail = "".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="do not ask before erasing an existing database")
    parser.add_argument("--no-seed", action="store_true", help="create the tables only")
    args = parser.parse_args()

    import pymysql
    from backend.config import get_settings
    s = get_settings()

    try:
        conn = pymysql.connect(host=s.DB_HOST, port=s.DB_PORT, user=s.DB_USER, password=s.DB_PASSWORD, charset="utf8mb4", autocommit=True)
    except pymysql.err.OperationalError as e:
        print(f"Could not connect to MySQL at {s.DB_HOST}:{s.DB_PORT} as '{s.DB_USER}'.\n  {e}\n"
              "Check that MySQL is running and that DB_USER / DB_PASSWORD in your .env file are correct.")
        return 1
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'discodeal'")
    if cur.fetchone()[0] and not args.yes:
        answer = input("A 'discodeal' database with tables already exists. Running this ERASES all its data.\nType YES to continue: ")
        if answer.strip() != "YES":
            print("Cancelled. Nothing was changed.")
            return 0

    files = ["schema.sql"] + ([] if args.no_seed else ["seed.sql"])
    for name in files:
        sql = (ROOT / "database" / name).read_text(encoding="utf-8")
        stmts = split_sql(sql)
        for n, stmt in enumerate(stmts, 1):
            try:
                cur.execute(stmt)
            except pymysql.MySQLError as e:
                print(f"\nError in {name}, statement {n}:\n  {e}\n\n{stmt[:300]}")
                return 1
        print(f"Ran {name} ({len(stmts)} statements)")
    cur.execute("USE discodeal")
    for table in ("users", "categories", "shops", "discounts", "deal_submissions", "favorites", "shop_scrapers"):
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        print(f"  {table}: {cur.fetchone()[0]} rows")
    print("\nDatabase ready." + ("" if args.no_seed else "\nSample logins: admin@discodeal.com / Admin@12345   and   user@discodeal.com / User@12345\nChange these passwords after your first login."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
