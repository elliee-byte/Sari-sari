"""One-time destructive reset of all user accounts and user-owned marketplace data.

Run from the project root with: python reset_accounts.py
A timestamped SQLite backup is created before any records are deleted.
"""
from datetime import datetime
from pathlib import Path
import sqlite3

from sqlalchemy.engine import make_url

from config import Config


def sqlite_file_path(database_uri):
    url = make_url(database_uri)
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        raise RuntimeError("This reset script requires a file-backed SQLite DATABASE_URL.")
    path = Path(url.database)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent / path
    return path.resolve()


def main():
    database_path = sqlite_file_path(Config.SQLALCHEMY_DATABASE_URI)
    if not database_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {database_path}")

    backup_path = database_path.with_name(
        f"{database_path.stem}.backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}{database_path.suffix}"
    )
    with sqlite3.connect(database_path) as source, sqlite3.connect(backup_path) as backup:
        source.backup(backup)

    print(f"Database: {database_path}")
    print(f"Backup created: {backup_path}")
    print("\nThis will permanently delete:")
    print("- Every user account")
    print("- Every listing and its listing-image records")
    print("- Every favorite")
    print("- Every order")
    print("- Every shopping-bag/cart item")
    print("- Any pending email login-verification codes")
    print("- Uploaded profile photos and listing photos referenced by those records")
    print("Shared product categories will be kept.")
    if input('\nType RESET to continue: ').strip() != "RESET":
        print("Confirmation did not match. No records were deleted.")
        return

    # Import the app only after the backup so startup cannot modify the DB first.
    from app import create_app
    from app.extensions import db
    from app.models import User, ListingImage

    app = create_app()
    with app.app_context():
        upload_dir = Path(app.config["UPLOAD_FOLDER"])
        uploaded_names = {name for (name,) in db.session.query(ListingImage.filename).all() if name}
        uploaded_names.update(name for (name,) in db.session.query(User.profile_photo).all() if name)

        # Child rows are removed before their parent rows to satisfy SQLite foreign keys.
        deleted = {}
        with db.engine.begin() as connection:
            for table in ("login_verification", "order", "cart_item", "favorite", "listing_image", "listing", "user"):
                result = connection.exec_driver_sql(f'DELETE FROM "{table}"')
                deleted[table] = result.rowcount

        removed_files = 0
        for filename in uploaded_names:
            candidate = (upload_dir / filename).resolve()
            if candidate.parent == upload_dir.resolve() and candidate.is_file():
                candidate.unlink()
                removed_files += 1

        print("\nReset completed.")
        for table, count in deleted.items():
            print(f"Deleted {count} row(s) from {table}.")
        print(f"Removed {removed_files} referenced upload file(s).")
        print("Product categories were kept.")


if __name__ == "__main__":
    main()
