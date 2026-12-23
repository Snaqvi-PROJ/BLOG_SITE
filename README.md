# Commonplace

A small Flask blogging application. Visitors can read every post; signed-in users can publish posts, edit or delete only their own, and reset their password. Accounts use normalized, unique email addresses and hashed passwords. SQLite is the local database, server-rendered forms are CSRF-protected, and the Pages frontend authenticates its API requests with signed bearer tokens.

## Requirements

- Python 3.9 or newer
- The project-local dependencies listed in `requirements.txt`

## Set up and run

From the project directory, create and activate a local virtual environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Configure a secret key for this shell (generate a fresh value):

```sh
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
```

Create the SQLite database and start the development server:

```sh
python -m flask --app app init-db
python -m flask --app app run --debug
```

Visit <http://127.0.0.1:5000>. The local database is stored at `instance/blog.sqlite`.

After installing dependencies, run the app from the project directory with this single line:

```sh
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"; .venv/bin/python -m flask --app app init-db && .venv/bin/python -m flask --app app run --debug
```

The database URI can be overridden with `DATABASE_URL`. Set a stable, private `SECRET_KEY` in the deployment environment and set `SESSION_COOKIE_SECURE=true` when serving over HTTPS. The local default leaves the secure-cookie flag off so HTTP development works. Do not use Flask's debug server in production.

Users who cannot log in should contact the site administrator. Configure and create the administrator account before starting the server:

```sh
export ADMIN_EMAIL=admin@test.com
python -m flask --app app init-db
python -m flask --app app create-admin
```

The create command prompts for a password without echoing it. Public registration cannot claim the configured administrator email. Do not use a shared/default password such as `admin`; passwords are stored as hashes. After signing in with the administrator account, use **Manage accounts** to enable or disable users and reset their passwords after verifying requests out of band. The reset form asks only for the new password. Keep `SECRET_KEY` stable and private.

## GitHub Pages and GitLab Pages

Pages only serves static files, so the complete application runs as a static JavaScript frontend plus the Flask JSON API and PostgreSQL database on Render. Accounts, login, password changes, post ownership, admin password resets, and enable/disable controls are handled by the API; no user or post data is stored in the Pages site.

1. Deploy the backend and database from `render.yaml`. Set `ADMIN_EMAIL` and `CORS_ALLOWED_ORIGINS` when Render prompts for them. The CORS origins should be the exact origins of the GitHub Pages and GitLab Pages sites, comma-separated.
2. Set the GitHub Actions repository variable `API_BASE_URL` to the actual HTTPS origin of the deployed Render API (for example, `https://your-service.onrender.com`, without `/api/v1`). For GitLab Pages, configure the same value as a CI/CD variable. The GitHub workflow checks the API health endpoint and Pages CORS permission before publishing.
3. Under repository **Settings → Pages → Build and deployment**, select **GitHub Actions** as the source. Do not select deployment from a branch; that can publish repository files such as this README instead of the built frontend. The workflow deploys on pushes to `main`. GitLab Pages deploys on the default branch.
4. Create the administrator account in the Render shell with `python -m flask --app app create-admin` after setting `ADMIN_EMAIL`. The CLI prompts for a private password.

For local frontend builds, run `API_BASE_URL=https://your-backend.example.com python scripts/build_pages.py --output-dir public`. The previous `flask export-pages` command remains available only for a read-only static snapshot; it does not provide application features.

The Render database starts empty; the local `instance/blog.sqlite` data is not uploaded or migrated automatically.

## Run tests

With the project virtual environment activated:

```sh
pytest
```
