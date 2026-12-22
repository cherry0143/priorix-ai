"""Set or reset a password: `python -m scripts.set_password you@example.com`. Signs the account out everywhere."""
from __future__ import annotations

import argparse
import getpass

from app.config import get_settings
from app.database import build_engine, build_session_factory, init_database
from app.schemas.account import MAX_PASSWORD, MIN_PASSWORD
from app.services import accounts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    email = parser.parse_args().email.strip().lower()
    engine = build_engine(get_settings().database_url)
    init_database(engine)
    with build_session_factory(engine)() as session:
        user = accounts.find_user(session, email)
        if user is None:
            raise SystemExit(f"There is no account for {email}")
        password = getpass.getpass("New password: ")
        if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
            raise SystemExit(f"Use {MIN_PASSWORD} to {MAX_PASSWORD} characters")
        if password != getpass.getpass("Repeat it: "):
            raise SystemExit("The passwords do not match")
        accounts.set_password(session, user, password)
        session.commit()
    print(f"Password set for {email}")


if __name__ == "__main__":
    main()
