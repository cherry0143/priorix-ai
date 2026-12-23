"""Set or reset a password: `python -m scripts.set_password you@example.com`. Signs the account out everywhere.

With `--turn-off-two-step` it also removes two-step verification, for a lost phone without recovery codes.
"""
from __future__ import annotations

import argparse
import getpass

from app.config import get_settings
from app.database import build_engine, build_session_factory, init_database
from app.schemas.account import MAX_PASSWORD, MIN_PASSWORD
from app.services import accounts, second_factor


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("email")
    parser.add_argument("--turn-off-two-step", action="store_true")
    args = parser.parse_args()
    email = args.email.strip().lower()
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
        if args.turn_off_two_step:
            second_factor.turn_off(session, user)
        session.commit()
    print(f"Password set for {email}")


if __name__ == "__main__":
    main()
