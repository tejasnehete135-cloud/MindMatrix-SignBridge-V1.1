import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.services.admin_users import promote_existing_user


def main():
    parser = argparse.ArgumentParser(
        description="Promote an existing local SignBridge account to admin."
    )
    parser.add_argument("email", help="Email of an existing local account")
    args = parser.parse_args()
    try:
        promote_existing_user(args.email)
    except (ValueError, LookupError) as exc:
        parser.error(str(exc))
    print("Existing account promoted to admin.")


if __name__ == "__main__":
    main()
