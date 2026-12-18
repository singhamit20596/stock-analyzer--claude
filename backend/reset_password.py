"""Forgot your password? Set a new one, here on the laptop.

Run via reset-password.command (double-click it in Finder). Deliberately not a
web page: anyone who can run this can already read the database, so it adds no
new way in. Signs that login out everywhere and updates the website too.
"""
import getpass
import sys

import models
from database import SessionLocal
from services import auth_engine, cloud_publish


def main() -> int:
    db = SessionLocal()
    try:
        names = [u.username for u in db.query(models.User).order_by(models.User.username)]
        if not names:
            print("No logins exist yet. Open the app and create one.")
            return 1
        print("Logins:", ", ".join(names))
        username = input("Username to reset: ").strip().lower()
        user = auth_engine.find_user(db, username)
        if user is None:
            print(f"No login called '{username}'.")
            return 1

        password = getpass.getpass("New password (typing is hidden): ")
        problem = auth_engine.validate_credentials(user.username, password)
        if problem:
            print(problem)
            return 1
        if getpass.getpass("Type it again: ") != password:
            print("The two passwords don't match. Nothing changed.")
            return 1

        user.password_hash = auth_engine.hash_password(password)
        db.query(models.UserSession).filter(models.UserSession.user_id == user.id).delete()
        db.commit()
        print(f"Password changed for '{user.username}'. Old sessions are signed out.")
    finally:
        db.close()

    if cloud_publish.configured():
        print("Updating the website...")
        result = cloud_publish.publish_now("password reset")
        print("Website updated (live in about a minute)." if result.get("published")
              else f"Website not updated yet: {result.get('reason')}. It will catch up next time the app starts.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
