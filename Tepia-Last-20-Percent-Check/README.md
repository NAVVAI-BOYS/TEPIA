# The Last 20% Check (Tepia)

Single file lead magnet app plus a small Flask wrapper so it can run as a real service.

## Files
- `static/index.html` - the whole app. Open it directly in a browser and it runs standalone in demo mode.
- `app.py` - Flask wrapper: serves the page, captures leads, exposes a CSV.
- `render.yaml` - Render blueprint.

## Render settings
- Root Directory: leave blank if this folder is the repo root, otherwise set it to this folder.
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
- Health Check Path: `/healthz`

## Environment variables
- `ADMIN_KEY` - required to read the leads endpoints. Render generates one.
- `RESEND_API_KEY` - optional. Without it the page says email sending is not switched on.
- `FROM_EMAIL`, `NOTIFY_EMAIL` - default to info@navvai.com.
- `DATA_DIR` - set to `/var/data` and attach a disk, or leads only survive in the Render log.

## Endpoints
- `/` the app
- `/healthz` health check
- `/api/config` tells the page whether it is live and whether email is on
- `POST /api/lead` capture
- `/api/leads.json?key=ADMIN_KEY`
- `/api/leads.csv?key=ADMIN_KEY`

## Where leads land
Three places on purpose, so none is a single point of failure: a `LEAD` line in the Render log,
`data/leads.json` on the disk, and a Resend email if the key is set.

## Local run
```
pip install -r requirements.txt
python app.py
```
