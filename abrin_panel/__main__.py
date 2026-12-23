"""Administrative CLI. Passwords are entered interactively, never as command arguments."""
import argparse
import getpass
import os

from .database import Database


def main():
    parser = argparse.ArgumentParser(description="ABRIN Operator Panel administration")
    parser.add_argument("--database", default=os.getenv("ABRIN_DATABASE", "data/abrin.sqlite3"))
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-user")
    create.add_argument("username")
    create.add_argument("--role", choices=("admin", "operator", "viewer"), default="viewer")
    create.add_argument("--extension", default="")
    reset = sub.add_parser("reset-password")
    reset.add_argument("username")
    args = parser.parse_args()
    password = getpass.getpass("Password (12+ characters): ")
    if password != getpass.getpass("Confirm password: "):
        parser.error("Passwords do not match")
    db = Database(args.database)
    if args.command == "create-user":
        db.create_user(args.username, password, args.role, args.extension)
        print("Account created.")
    else:
        with db.connect() as conn:
            user = conn.execute("SELECT id FROM users WHERE username=?", (args.username,)).fetchone()
        if not user:
            parser.error("Account not found")
        db.change_password(user["id"], password)
        print("Password changed; existing sessions revoked.")


if __name__ == "__main__":
    main()
