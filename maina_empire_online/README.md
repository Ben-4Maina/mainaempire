# Vanman — Unified Control Center

An online-ready Flask business operations platform built by extending the original `monolith_app.py` project.

## Included modules

- Empire overview dashboard and recent order activity
- Orders register with pending / verified / cancelled payment states
- Expense register
- Marketing and advertising activity log
- Customer directory
- Subsidiary register and launch waves
- Moturi Family Trust 80 / 1 / 19 management allocation view
- Administrator and staff accounts with role checks
- Revocable API credentials (secret shown once; only SHA-256 hash stored)
- Audit trail for key administrative and operational actions
- CSV export of orders
- Health endpoint at `/health`
- Optional import utility for the old SQLite ledger

## Important behaviour and limitations

1. **No live payment processor is connected.** Orders default to PENDING. A workspace administrator can mark an order VERIFIED only after checking the actual payment in the provider/bank. The old application marked orders SETTLED automatically; this release does not trust that old status.
2. **No M-Pesa credentials or webhook are included.** Add a provider integration only after creating a Daraja account, configuring callback URLs, and implementing signature / callback validation and idempotency.
3. **No live email or carrier integration is included.** Marketing activity and shipment references are records, not sent emails or carrier bookings.
4. The sample `/api/v1/usage` endpoint validates an issued bearer token and returns its tier. It is not yet a metered production API gateway.
5. Treasury calculations are management estimates, not bank transfers, tax calculations, audited accounts, legal trust instructions or proof of distributable reserves.
6. SQLite is suitable for local testing. Use the attached PostgreSQL database configuration for hosted deployment. Configure backups and retention before real business use.
7. The first account created at `/setup` is an administrator. Do not expose the app publicly until a strong `SECRET_KEY`, HTTPS, PostgreSQL, backup policy and administrator credentials are configured.

## Official business contact

The public Vanman contact email is `vanmanltd052@gmail.com`. The application uses this as its default public contact address across the website, trust page and privacy contact details. Set `PUBLIC_CONTACT_EMAIL` in the deployment environment only if the official address changes. This published address does not by itself configure Gmail OAuth or the account used to send automated messages.

## Run locally (Windows)

1. Install Python 3.11 or newer.
2. Extract this folder.
3. Double-click `RUN_NOW.bat`, or run:

   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   ```

4. Visit `http://127.0.0.1:5000/setup` and create the first administrator.
5. Sign in and start with customers, subsidiaries, orders and expenses.

## Deploy online with Render

1. Create a private Git repository and upload the contents of this folder.
2. In Render, choose **New → Blueprint** and connect that repository.
3. Render reads `render.yaml` and provisions a web service plus PostgreSQL database.
4. Confirm `SECRET_KEY` is generated, `DATABASE_URL` points to PostgreSQL, and `COOKIE_SECURE=1`.
5. Deploy, open the service URL, and complete `/setup`.
6. Enable database backups and configure a custom domain / HTTPS if needed.
7. Keep the repository private. Never commit credentials, customer exports, `.env` files or production database files.

The deployment file selects Render's `basic-256mb` database plan; check current Render pricing and availability before deploying. You can instead provision an appropriate managed PostgreSQL database and set `DATABASE_URL`.

## Import data from the original version

The original uploaded ZIP contains `monolith_app.py`, `RUN_NOW.bat`, and `BUILD_EXE.bat`; it does not include an existing `empire_ledger.db` database file. If you have a database file created by the old app, copy it into this folder or provide its path and run:

```powershell
python migrate_legacy.py "C:\path\to\empire_ledger.db"
```

Legacy orders are imported as **PENDING** because the old application automatically wrote `SETTLED` without proof of payment. Review each payment and mark it verified only after confirming receipt. The migration utility carries over order records, marketing logs and subsidiary records.

## Security checklist before production

- Use a unique, randomly generated `SECRET_KEY`.
- Use HTTPS and `COOKIE_SECURE=1`.
- Use PostgreSQL with restricted credentials and automated backups.
- Keep dependencies patched and review access logs.
- Create named accounts; do not share administrator credentials.
- Use a password manager and strong unique passwords.
- Add rate limiting, password reset / MFA, monitoring and tested restore procedures before broad public access.
- Add verified M-Pesa / payment callbacks, idempotency, email delivery and carrier APIs as separate integrations with secrets stored in environment variables.
