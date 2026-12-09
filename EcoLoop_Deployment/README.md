# EcoLoop — Deployment Package

A responsive campus resource-sharing web app built with Flask, SQLite, vanilla JavaScript and a premium glassmorphism interface.

**Brand:** EcoLoop by GRAP Technologies  
**Brand date:** EST. 05 OCT 2026

## Included features

- Responsive overview dashboard and live platform counters
- Email/password registration and login; password hashes are stored, not plaintext passwords
- Marketplace with keyword and category filters
- Create, edit and delete your own listings
- Exchange requests, owner accept/decline actions, and participant completion action
- Incoming/outgoing exchange views
- College directory generated from registered member profiles
- Personal impact dashboard (the CO₂ number is explicitly an illustrative estimate, not a measured result)
- Profile editing and password change
- Light/dark appearance toggle
- SQLite database initialization and additive migration for profile fields
- Basic security headers, secure cookie option, request size limit, and production Gunicorn entry point

## Run locally (Windows)

1. Install Python 3.11 or 3.12.
2. Open Command Prompt in this folder.
3. Create and activate a virtual environment:

   ```bat
   py -3.12 -m venv .venv
   .venv\Scripts\activate
   ```

4. Install dependencies:

   ```bat
   python -m pip install -r requirements.txt
   ```

5. Start the site:

   ```bat
   python app.py
   ```

6. Open `http://127.0.0.1:5000`.

The supplied `database.db` is a copy of the uploaded database. It contains the existing tables and currently has no registered users, listings or exchanges. Keep a backup before replacing it with a production database.

## Deploy on Render

This project includes `render.yaml` configured for a Render web service with a persistent disk mounted at `/var/data`.

1. Create a GitHub repository and upload the **contents** of this folder (not the parent folder).
2. In Render, choose **New + → Blueprint** and connect that repository.
3. Render reads `render.yaml`, installs `requirements.txt`, and starts Gunicorn.
4. Wait for the first deployment and open the generated `onrender.com` URL.
5. In the Render service environment, confirm `ECOLOOP_SECRET_KEY` is a generated long random value, `DATABASE_PATH=/var/data/database.db`, `ECOLOOP_DATA_DIR=/var/data`, and `COOKIE_SECURE=1`.
6. Confirm the persistent disk is attached at `/var/data`. The first deployment initializes an empty database on that disk. If you need the records from the supplied local database, import/restore that database into the persistent disk before real users start registering.

**Important:** SQLite data must live on persistent storage. Do not rely on an ephemeral deployment filesystem for production data. The Render disk in the blueprint is a paid persistent-storage feature; check Render's current pricing before deploying. Never publish `.env` files or real secrets in GitHub.

## Environment variables

| Variable | Purpose |
|---|---|
| `ECOLOOP_SECRET_KEY` | Flask session signing secret; use a long random value in production |
| `ECOLOOP_DATA_DIR` | Directory for SQLite data |
| `DATABASE_PATH` | Full path to SQLite database file |
| `COOKIE_SECURE` | Set to `1` when served over HTTPS |
| `FLASK_DEBUG` | Keep `0` in production |
| `PORT` | Optional port; hosting provider supplies it |

## Important operational notes

- College entries are derived from registered users; no fake college records are preloaded.
- Marketplace items are user-submitted. Arrange safe handover directly and do not share private information publicly.
- The CO₂ estimate is illustrative (`2 kg` per accepted/completed exchange) and is not a verified environmental metric.
- This is a functional starter deployment, not a fully audited enterprise platform. Before a large public launch, add email verification, password reset, abuse reporting/moderation, automated backups, monitoring, and a documented privacy policy/terms of use.
- If you change `DATABASE_PATH`, make sure the target directory exists and is writable by the app process.

## Health check

After deployment, open `/health`. A healthy service returns JSON similar to `{"app":"EcoLoop","status":"ok"}`.
