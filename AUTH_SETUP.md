# Raktasetu authentication backend setup

This branch adds a FastAPI service for email OTP registration, login, and authenticated profile lookup.

## Deploy the backend
1. Create a PostgreSQL database (Render Postgres or another managed provider).
2. Deploy this repository's `auth-backend-integration` branch as a Render web service using `render.yaml`.
3. Set `DATABASE_URL` to the managed PostgreSQL connection string.
4. Set `SMTP_USER` to a Gmail address and `SMTP_APP_PASSWORD` to a Google App Password (requires Google 2-Step Verification). Never use your normal Gmail password.
5. Set `APP_SECRET` and `PASSWORD_PEPPER` to long random secrets.
6. After deployment, test `/health` and copy the service URL for the frontend API configuration.

## API endpoints
- `POST /auth/send-otp` with `{ "email": "..." }`
- `POST /auth/register` with name, email, password, role and six-digit otp
- `POST /auth/login` with email and password
- `GET /auth/me` with Bearer token

OTP codes expire after 10 minutes; resend is limited to once per minute and five requests per hour per email. Five incorrect attempts invalidate the code.

## Important
This API is a separate service from the existing Streamlit database and does not yet synchronize its new web accounts into the Streamlit user tables. Do not use it for production patient records or live donor location until a reviewed integration and privacy/security deployment are completed. Use a managed PostgreSQL database; do not use ephemeral local SQLite in hosting.
