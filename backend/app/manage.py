"""Admin commands for a machine with a shell:  python -m app.manage reset-password <username> <new-password>
(On hosts without a shell, e.g. Render free: set RESET_ADMIN_PASSWORD=1 + ADMIN_PASSWORD, restart once, then remove it.)"""
import sys

from . import auth, db


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "reset-password":
        user, pw = argv[1], argv[2]
        if len(pw) < 8:
            print("Password must be at least 8 characters.")
            return 1
        db.init_db()
        if not db.one("SELECT id FROM users WHERE username=?", (user,)):
            print(f"No user named {user!r}.")
            return 1
        db.execute("UPDATE users SET password_hash=? WHERE username=?", (auth.hash_password(pw), user))
        print(f"Password of {user!r} changed.")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
