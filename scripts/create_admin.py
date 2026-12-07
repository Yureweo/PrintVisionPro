"""Create the first PRINTMANAGER administrator with Argon2 password hashing."""
from pathlib import Path
import sys
from getpass import getpass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from argon2 import PasswordHasher
from app import create_app
from app.extensions import db
from app.models import Role, User

def main():
    username = input("Username: ").strip()
    email = input("Corporate email: ").strip().lower()
    full_name = input("Full name: ").strip()
    password = getpass("Initial password (12+ characters): ")
    confirm = getpass("Confirm password: ")
    if not all((username, email, full_name, password)):
        raise SystemExit("All fields are required.")
    if password != confirm or len(password) < 12:
        raise SystemExit("Passwords must match and contain at least 12 characters.")
    app = create_app()
    with app.app_context():
        if User.query.filter((User.username == username) | (User.email == email)).first():
            raise SystemExit("A user with that username or email already exists.")
        if User.query.filter(User.roles.any(Role.name == "Administrator")).first():
            raise SystemExit("An administrator already exists; refusing duplicate bootstrap.")
        role = Role.query.filter_by(name="Administrator").first()
        if role is None:
            role = Role(name="Administrator")
            db.session.add(role)
            db.session.flush()
        user = User(username=username, email=email, full_name=full_name,
                    password_hash=PasswordHasher().hash(password), is_active=True)
        user.roles.append(role)
        db.session.add(user)
        db.session.commit()
        print("Administrator created. On first login, mandatory authenticator enrollment is required.")

if __name__ == "__main__":
    main()
