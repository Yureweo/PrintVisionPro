"""Create an administrator user record after database migrations.

Note: the current project has no login/authentication implementation yet.
This creates the User and Administrator Role records only.
"""
from pathlib import Path
import sys
from getpass import getpass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import create_app  # noqa: E402
from app.extensions import bcrypt, db  # noqa: E402
from app.models import Role, User  # noqa: E402


def main():
    username = input("Username: ").strip()
    email = input("Email: ").strip().lower()
    full_name = input("Full name: ").strip()
    password = getpass("Initial password: ")
    confirm = getpass("Confirm password: ")
    if not all((username, email, full_name, password)):
        raise SystemExit("All fields are required.")
    if password != confirm:
        raise SystemExit("Passwords do not match.")
    if len(password) < 12:
        raise SystemExit("Use a password with at least 12 characters.")

    app = create_app()
    with app.app_context():
        if User.query.filter((User.username == username) | (User.email == email)).first():
            raise SystemExit("A user with that username or email already exists.")
        role = Role.query.filter_by(name="Administrator").first()
        if role is None:
            role = Role(name="Administrator")
            db.session.add(role)
        user = User(
            username=username,
            email=email,
            full_name=full_name,
            password_hash=bcrypt.generate_password_hash(password).decode("utf-8"),
            is_active=True,
        )
        user.roles.append(role)
        db.session.add(user)
        db.session.commit()
        print(f"Created administrator user record: {username}")
        print("Reminder: authentication/login and RBAC enforcement are not implemented yet.")


if __name__ == "__main__":
    main()
