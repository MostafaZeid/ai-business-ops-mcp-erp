"""Legacy Government / Old ERP Web Portal Mock (No JSON API).

Designed specifically to test Agent #8 (Playwright / Browser-use Automation Agent):
- HTML form-based login with session cookie (`fde_legacy_session`)
- HTML table of Customs & Shipment Clearances
- HTML form submission to register a new customs clearance permit
"""

from __future__ import annotations

from fastapi import Cookie, FastAPI, Form, Response
from fastapi.responses import HTMLResponse, RedirectResponse

app = FastAPI(title="Legacy Customs & ERP Portal Mock (No JSON API)")

VALID_USER = "admin"
VALID_PASS = "LegacyPass2026!"
VALID_SESSION_TOKEN = "LEGACY_SESSION_ACTIVE_2026"

SHIPMENTS: list[dict[str, str]] = [
    {
        "declaration_id": "DEC-KSA-7701",
        "po_number": "PO-2026-1001",
        "port": "Jeddah Islamic Port",
        "status": "CLEARED",
        "duty_sar": "1,200.00",
    },
    {
        "declaration_id": "DEC-KSA-7702",
        "po_number": "PO-2026-1003",
        "port": "King Abdulaziz Port Dammam",
        "status": "PENDING_INSPECTION",
        "duty_sar": "2,100.00",
    },
]


def _render_layout(title: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{title}</title>
  <style>
    body {{ font-family: Arial, sans-serif; background: #f3f4f6; margin: 32px; color: #111827; }}
    .card {{ background: #ffffff; padding: 24px; border: 1px solid #d1d5db; max-width: 820px; margin: auto; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
    th, td {{ border: 1px solid #9ca3af; padding: 8px 10px; text-align: left; }}
    th {{ background: #e5e7eb; }}
    input, select, button {{ padding: 8px; margin: 6px 0; }}
    .err {{ color: #b91c1c; font-weight: bold; }}
  </style>
</head>
<body>
  <div class="card">
    <h2>Legacy Enterprise &amp; Customs Portal v1.4</h2>
    {body_html}
  </div>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def login_page(error: str = "") -> str:
    err_html = f'<p class="err">{error}</p>' if error else ""
    body = f"""
    {err_html}
    <form method="post" action="/login">
      <label for="username">Username:</label><br />
      <input id="username" name="username" type="text" required /><br />
      <label for="password">Password:</label><br />
      <input id="password" name="password" type="password" required /><br />
      <button type="submit">Sign In to Legacy Portal</button>
    </form>
    """
    return _render_layout("Legacy Portal Login", body)


@app.post("/login")
def login_submit(username: str = Form(...), password: str = Form(...)) -> Response:
    if username == VALID_USER and password == VALID_PASS:
        resp = RedirectResponse(url="/dashboard", status_code=303)
        resp.set_cookie(key="fde_legacy_session", value=VALID_SESSION_TOKEN, httponly=True)
        return resp
    return RedirectResponse(url="/?error=Invalid+credentials", status_code=303)


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(fde_legacy_session: str | None = Cookie(default=None)) -> Response:
    if fde_legacy_session != VALID_SESSION_TOKEN:
        return RedirectResponse(url="/?error=Session+required", status_code=303)

    rows_html = "".join(
        f"<tr>"
        f"<td>{s['declaration_id']}</td>"
        f"<td>{s['po_number']}</td>"
        f"<td>{s['port']}</td>"
        f"<td>{s['status']}</td>"
        f"<td>{s['duty_sar']}</td>"
        f"</tr>"
        for s in SHIPMENTS
    )
    body = f"""
    <p>Logged in as <strong>{VALID_USER}</strong></p>
    <h3>Active Customs Clearances</h3>
    <table id="shipments-table">
      <thead>
        <tr><th>Declaration ID</th><th>PO Number</th><th>Port</th><th>Status</th><th>Duty (SAR)</th></tr>
      </thead>
      <tbody>{rows_html}</tbody>
    </table>
    <h3>Submit New Clearance Permit</h3>
    <form method="post" action="/submit-clearance">
      <input name="declaration_id" placeholder="Declaration ID (e.g. DEC-KSA-7703)" required />
      <input name="po_number" placeholder="PO Number (e.g. PO-2026-1002)" required />
      <input name="port" placeholder="Port Name" required />
      <input name="duty_sar" placeholder="Duty SAR" required />
      <button type="submit">Register Clearance</button>
    </form>
    """
    return HTMLResponse(_render_layout("Legacy Portal Dashboard", body))


@app.post("/submit-clearance")
def submit_clearance(
    declaration_id: str = Form(...),
    po_number: str = Form(...),
    port: str = Form(...),
    duty_sar: str = Form(...),
    fde_legacy_session: str | None = Cookie(default=None),
) -> Response:
    if fde_legacy_session != VALID_SESSION_TOKEN:
        return RedirectResponse(url="/?error=Session+required", status_code=303)

    SHIPMENTS.append(
        {
            "declaration_id": declaration_id,
            "po_number": po_number,
            "port": port,
            "status": "SUBMITTED",
            "duty_sar": duty_sar,
        }
    )
    return RedirectResponse(url="/dashboard", status_code=303)
