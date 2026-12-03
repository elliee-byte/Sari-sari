# Sari-Sari Tech

A Flask + SQLite starter for an independent TUP Manila student marketplace.

## Included in this first working version
- Responsive homepage and marketplace
- Predefined product categories
- Search, category, condition, price, and status filters
- Product detail pages
- Student account registration and two-step email-code login (TUP email or Gmail)
- One account can browse and sell
- Create, edit, and delete your own listings
- Up to five product photos (local upload)
- Favorites for logged-in users
- Shopping bag with quantity checks and stock updates at checkout
- Buyer order history and seller order management (pending orders can be confirmed or cancelled)
- Editable student profiles and public seller profiles
- Admin account enable/disable controls
- Available / Reserved / Sold listing states
- Sold listings are excluded from public marketplace results
- SQLite database and automatic starter-category seeding

## Requirements
- Python 3.10 or newer
- VS Code (recommended)

## Run on Windows
1. Extract the ZIP file.
2. Open the `sari_sari_tech` folder in VS Code.
3. Open Terminal > New Terminal.
4. Create a virtual environment:

   `py -m venv .venv`

5. Activate it:

   PowerShell: `.venv\\Scripts\\Activate.ps1`

   If PowerShell blocks activation, use Command Prompt:
   `.venv\\Scripts\\activate.bat`

6. Install packages:

   `python -m pip install -r requirements.txt`

7. Start the website:

   `python run.py`

8. Open `http://127.0.0.1:5000` in your browser.

The database is created automatically on first run.

## Important prototype notes
- This is the first development milestone, not the complete production platform.
- Registration accepts only @tup.edu.ph and @gmail.com addresses. Login requires a valid password followed by a six-digit email code. Email ownership is checked at login, while student eligibility status remains a separate workflow.
- Do not use real student information for public demonstrations yet.
- The default secret key is for local development only. Set a strong, private `SECRET_KEY` in `.env` before deployment. Never commit `.env` to GitHub.
- Logout is a POST action protected by CSRF. Uploaded images are checked by actual image format, file extension, dimensions, and request-size limits.
- Images are stored locally in `instance/uploads/`. A hosted deployment will need persistent storage.
- Payment, delivery, and in-app messaging are intentionally not included. Buyers and sellers arrange transactions independently.
- Admin moderation, reports, announcements, notification center, saved searches, and password reset are planned for later milestones.

## Email verification setup

Login sends a six-digit, one-time code to the email address saved on the account. Codes expire after 10 minutes, allow up to five incorrect attempts, and can be resent after 60 seconds. The app stores only a keyed hash of the code, not the code itself.

Configure an SMTP account in your local `.env` file (never commit this file):

```env
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USE_SSL=false
MAIL_USERNAME=your-sending-email@gmail.com
MAIL_PASSWORD=your-google-app-password
MAIL_DEFAULT_SENDER=your-sending-email@gmail.com
MAIL_TIMEOUT=10
```

For Gmail, use a Google App Password with 2-Step Verification enabled; do not use your normal Gmail password. Other SMTP providers can be used by changing the server, port, and TLS settings. If SMTP is missing or unavailable, the app will show a clear error and will not log the user in. Existing database files need no manual migration; the login-code table is created automatically on startup.

## Reset all user accounts (destructive)
Run `python reset_accounts.py` only when you intentionally want to delete every account and all user-owned marketplace data. The script supports SQLite only, creates a timestamped database backup first, displays the database path, and requires the exact confirmation phrase `RESET`. It deletes orders, cart items, favorites, listing images, listings, and users; it keeps shared product categories. It also removes uploaded files referenced by deleted profiles and listings. Do not run this against a production database unless you intend to permanently erase those records.

## Project structure
```text
sari_sari_tech/
├── app/
│   ├── __init__.py
│   ├── extensions.py
│   ├── models.py
│   ├── routes.py
│   ├── templates/
│   └── static/
├── instance/
├── config.py
├── requirements.txt
├── reset_accounts.py
├── run.py
└── README.md
```
