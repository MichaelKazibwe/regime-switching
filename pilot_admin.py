"""Local console-only pilot invitations, revocation and SQLite backups."""

import argparse
import getpass
import json
from pathlib import Path

from pilot_auth import AuthStore


def provision_empty_history(auth, username, base_currency):
    """First-time, operator-only, frozen paper ledger. Never repoint existing histories."""
    import tempfile
    from uuid import uuid4
    from managed_accounts import AccountScope, ManagedPaperStore
    from managed_disaster_recovery import backup
    from pilot_history import private_history
    from strategy_receipts import atomic_json
    from writer_fencing import initialize

    if base_currency not in ("USD", "EUR", "GBP", "UGX"):
        raise ValueError("Unsupported reporting currency")
    state = auth.path.parent
    target = state / "paper-history"
    if target.exists() or target.is_symlink():
        raise ValueError("Existing history must be preserved")
    with auth.connection() as db:
        user = db.execute("SELECT id FROM users WHERE username=? AND active=1 AND role='tester' AND must_change=0",
                          (username.strip().lower(),)).fetchone()
    if not user:
        raise ValueError("Active tester with established password required")
    actor = user[0]
    scope = AccountScope("local-research", uuid4().hex)
    with tempfile.TemporaryDirectory(dir=state) as folder:
        root = Path(folder)
        store = ManagedPaperStore(root / "ledger.sqlite3")
        store.create_account(scope)
        with store.connect() as db:
            initialize(db)
        staged = root / "paper-history"
        backup(store.path, staged)
        atomic_json(staged / "bindings.json", {actor: dict(tenant=scope.tenant, account=scope.account,
                                                           base_currency=base_currency)}, exclusive=True)
        report = private_history(root, actor)
        if report["status"] != "INSUFFICIENT_OBSERVED_CLOSES" or report["observations"] != 0:
            raise ValueError("Expected an empty paper ledger")
        staged.rename(target)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("var/pilot/auth.sqlite3"))
    sub = parser.add_subparsers(dest="action", required=True)
    add = sub.add_parser("add-user")
    add.add_argument("username")
    add.add_argument("--role", choices=["viewer", "tester"], default="tester")
    revoke = sub.add_parser("revoke-user")
    revoke.add_argument("username")
    reset = sub.add_parser("reset-password")
    reset.add_argument("username")
    reset.add_argument("--reactivate", action="store_true")
    sub.add_parser("list-users")
    empty = sub.add_parser("init-paper-history")
    empty.add_argument("username")
    empty.add_argument("--base-currency", choices=("USD", "EUR", "GBP", "UGX"), required=True)
    backup = sub.add_parser("backup")
    backup.add_argument("destination", type=Path)
    args = parser.parse_args()
    auth = AuthStore(args.database)
    if args.action == 'add-user' and any(u['username'] == args.username.strip().lower() for u in auth.list_users()):
        parser.error('Account already exists. Use list-users or explicit reset-password; no credentials changed.')
    if args.action in {"add-user", "reset-password"}:
        password = getpass.getpass("Temporary password (12–256 characters): ")
        if password != getpass.getpass("Repeat temporary password: "):
            raise ValueError("Passwords do not match")
        if args.action == "add-user":
            auth.add_user(args.username, password, role=args.role)
        else:
            auth.reset_password(args.username, password, reactivate=args.reactivate)
        print("Temporary password saved. Password change is required at next login.")
    elif args.action == "revoke-user":
        auth.revoke_user(args.username)
        print("Account disabled and sessions revoked.")
    elif args.action == "init-paper-history":
        provision_empty_history(auth, args.username, args.base_currency)
        print("Frozen research ledger assigned. No holdings, cash or returns recorded.")
    elif args.action == "backup":
        auth.backup(args.destination)
        print("Private backup verified.")
    else:
        print(json.dumps(auth.list_users(), indent=2))


if __name__ == "__main__":
    main()
