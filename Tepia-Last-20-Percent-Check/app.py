import os, json, csv, io, threading, datetime
from flask import Flask, request, jsonify, send_from_directory, Response

app = Flask(__name__, static_folder="static", static_url_path="")

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "data"))
LEADS = os.path.join(DATA_DIR, "leads.json")
ADMIN_KEY = os.environ.get("ADMIN_KEY", "")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
FROM_EMAIL = os.environ.get("FROM_EMAIL", "info@navvai.com")
NOTIFY_EMAIL = os.environ.get("NOTIFY_EMAIL", "info@navvai.com")

os.makedirs(DATA_DIR, exist_ok=True)
_lock = threading.Lock()


def _read():
    try:
        with open(LEADS, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _write(rows):
    tmp = LEADS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    os.replace(tmp, LEADS)


def _send_email(lead):
    if not RESEND_API_KEY:
        return
    try:
        import requests
        g = lead.get("gate") or {}
        fit = lead.get("fit") or {}
        subject = "Last 20%% Check: %s at %s (%s)" % (
            (g.get("first", "") + " " + g.get("last", "")).strip(), g.get("co", ""), fit.get("tier", ""))
        body = "<pre style='font-family:ui-monospace,Menlo,monospace;font-size:13px'>%s</pre>" % json.dumps(lead, indent=2)[:60000]
        requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": "Bearer " + RESEND_API_KEY, "Content-Type": "application/json"},
            json={"from": FROM_EMAIL, "to": [NOTIFY_EMAIL], "subject": subject, "html": body},
            timeout=15,
        )
    except Exception as e:
        print("EMAIL_ERROR", e, flush=True)


@app.get("/healthz")
def healthz():
    return "ok", 200


@app.get("/api/config")
def config():
    return jsonify({"live": True, "email": bool(RESEND_API_KEY)})


@app.post("/api/lead")
def lead():
    data = request.get_json(silent=True) or {}
    data["received_at"] = datetime.datetime.utcnow().isoformat() + "Z"
    data["ip"] = request.headers.get("X-Forwarded-For", request.remote_addr)
    print("LEAD " + json.dumps(data, ensure_ascii=False), flush=True)
    with _lock:
        rows = _read()
        rows.append(data)
        try:
            _write(rows)
        except Exception as e:
            print("WRITE_ERROR", e, flush=True)
    threading.Thread(target=_send_email, args=(data,), daemon=True).start()
    return jsonify({"ok": True})


def _auth():
    return ADMIN_KEY and request.args.get("key") == ADMIN_KEY


@app.get("/api/leads.json")
def leads_json():
    if not _auth():
        return jsonify({"error": "unauthorised"}), 401
    return jsonify(_read())


@app.get("/api/leads.csv")
def leads_csv():
    if not _auth():
        return Response("unauthorised", status=401)
    rows = _read()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["received_at", "first", "last", "company", "email", "lane", "verdict",
                "weakest", "weakest_score", "gaps", "figure", "unit", "currency",
                "fit_tier", "fit_points", "fit_motion", "fit_why"])
    for r in rows:
        g = r.get("gate") or {}
        f = r.get("fit") or {}
        w.writerow([r.get("received_at", ""), g.get("first", ""), g.get("last", ""), g.get("co", ""),
                    g.get("email", ""), r.get("laneName", r.get("lane", "")), r.get("verdict", ""),
                    r.get("weakest", ""), r.get("weakestScore", ""), r.get("gaps", ""),
                    r.get("figure", ""), r.get("unit", ""), r.get("currency", ""),
                    f.get("tier", ""), f.get("points", ""), f.get("motion", ""),
                    "; ".join(f.get("why", []) or [])])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=tepia-leads.csv"})


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
