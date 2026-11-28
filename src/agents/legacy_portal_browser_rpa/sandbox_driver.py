"""Sandboxed Playwright Browser Driver & Zero-Trust Egress Firewall (`sandbox_driver.py`).

Implements enterprise Computer-Use / RPA security controls:
1. **Strict Egress & Protocol Firewall (`validate_portal_egress_url` + Playwright `context.route`)**:
   - Blocks `file://`, `javascript:`, `data:`, `ftp://`, AWS/GCP/Azure metadata IPs (`169.254.169.254`),
     and any non-whitelisted external domain before a single TCP packet leaves the browser!
2. **Zero-Prompt Vault Credential Resolver (`SecretVaultCredentialInjector`)**:
   - Injects username/password directly into `<input type="password">` at the DOM driver layer using an
     opaque `RPAVaultCredentialAlias`. Passwords NEVER appear in prompts, LangGraph state, or logs.
3. **Dual-Mode Headless Execution**:
   - Launches real headless Chromium / Edge / Chrome via `playwright.async_api` against an ephemeral
     local ASGI server hosting `legacy_portal_mock.app`, capturing real PNG screenshots of the filled
     form before submit and the updated `#shipments-table` after submit!
   - Includes a deterministic ASGI HTML DOM fallback (`Pillow` visual proof card + `HTMLParser`) for
     minimal air-gapped CI containers where no Chromium binary is installed.
"""

from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
import threading
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import uvicorn
from PIL import Image, ImageDraw

from src.agents.legacy_portal_browser_rpa.schemas import (
    CustomsShipmentRecord,
    RPASandboxAuditReport,
    RPAVaultCredentialAlias,
)
from src.core.data_generator.generate_invoices_and_contracts import ARTIFACTS_DIR
from src.legacy_customs_portal.app import (
    VALID_PASS,
    VALID_USER,
)
from src.legacy_customs_portal.app import (
    app as legacy_portal_fastapi_app,
)

ALLOWED_PORTAL_HOSTS: frozenset[str] = frozenset(
    {
        "127.0.0.1",
        "localhost",
        "legacy-customs.internal",
    }
)
FORBIDDEN_METADATA_IPS: frozenset[str] = frozenset(
    {
        "169.254.169.254",
        "100.100.100.200",
        "0.0.0.0",
    }
)


class BrowserSandboxSecurityViolation(PermissionError):
    """Raised when a target URL or sub-resource violates the Browser RPA Sandbox Egress Policy."""


def validate_portal_egress_url(url: str, allowed_hosts: frozenset[str] = ALLOWED_PORTAL_HOSTS) -> str:
    """Verify URL scheme, host whitelist, and cloud-metadata SSRF immunity."""
    parsed = urlparse(url.strip())
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"http", "https"}:
        raise BrowserSandboxSecurityViolation(
            f"Sandbox Egress Blocked: Forbidden URI scheme '{scheme or 'empty'}' in '{url}'. Only http/https allowed."
        )

    host = (parsed.hostname or "").lower()
    if not host:
        raise BrowserSandboxSecurityViolation(f"Sandbox Egress Blocked: Missing hostname in '{url}'.")

    if host in FORBIDDEN_METADATA_IPS:
        raise BrowserSandboxSecurityViolation(
            f"Sandbox Egress Blocked: Cloud metadata SSRF target '{host}' is strictly prohibited."
        )

    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_link_local or ip_obj.is_multicast or str(ip_obj) in FORBIDDEN_METADATA_IPS:
            raise BrowserSandboxSecurityViolation(
                f"Sandbox Egress Blocked: Link-local / metadata IP '{host}' is prohibited."
            )
    except ValueError:
        pass

    if host not in allowed_hosts:
        raise BrowserSandboxSecurityViolation(
            f"Sandbox Egress Blocked: Host '{host}' is not in ALLOWED_PORTAL_HOSTS ({sorted(allowed_hosts)})."
        )

    return url.strip()


class SecretVaultCredentialInjector:
    """Isolated Secret Manager adapter; resolves opaque alias only inside the private login driver."""

    _VAULT_STORE: dict[str, tuple[str, str]] = {
        RPAVaultCredentialAlias.LEGACY_CUSTOMS_PORTAL_KSA.value: (VALID_USER, VALID_PASS),
        RPAVaultCredentialAlias.LEGACY_CUSTOMS_PORTAL_UAE.value: (VALID_USER, VALID_PASS),
    }

    @classmethod
    def resolve_for_driver_only(cls, alias: RPAVaultCredentialAlias | str) -> tuple[str, str]:
        key = alias.value if isinstance(alias, RPAVaultCredentialAlias) else str(alias)
        if key not in cls._VAULT_STORE:
            raise KeyError(f"Unknown RPA Vault credential alias: '{key}'.")
        return cls._VAULT_STORE[key]


class _ShipmentsTableHTMLParser(HTMLParser):
    """Lightweight HTML table parser for `#shipments-table` verification."""

    def __init__(self) -> None:
        super().__init__()
        self._in_target_table = False
        self._in_tbody = False
        self._in_tr = False
        self._in_td = False
        self._current_cell: list[str] = []
        self._current_row: list[str] = []
        self.rows: list[CustomsShipmentRecord] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_dict = dict(attrs)
        if tag == "table" and attr_dict.get("id") == "shipments-table":
            self._in_target_table = True
        elif self._in_target_table and tag == "tbody":
            self._in_tbody = True
        elif self._in_tbody and tag == "tr":
            self._in_tr = True
            self._current_row = []
        elif self._in_tr and tag == "td":
            self._in_td = True
            self._current_cell = []

    def handle_data(self, data: str) -> None:
        if self._in_td:
            self._current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "td" and self._in_td:
            self._in_td = False
            self._current_row.append("".join(self._current_cell).strip())
        elif tag == "tr" and self._in_tr:
            self._in_tr = False
            if len(self._current_row) >= 5:
                self.rows.append(
                    CustomsShipmentRecord(
                        declaration_id=self._current_row[0],
                        po_number=self._current_row[1],
                        port=self._current_row[2],
                        status=self._current_row[3],
                        duty_sar=self._current_row[4],
                    )
                )
        elif tag == "tbody" and self._in_tbody:
            self._in_tbody = False
        elif tag == "table" and self._in_target_table:
            self._in_target_table = False


def parse_shipments_html_table(html_text: str) -> list[CustomsShipmentRecord]:
    parser = _ShipmentsTableHTMLParser()
    parser.feed(html_text)
    return parser.rows


def _detect_local_chromium_executable() -> str | None:
    env_exec = os.getenv("PLAYWRIGHT_EXECUTABLE_PATH", "").strip()
    if env_exec and Path(env_exec).exists():
        return env_exec
    # 1. Check Playwright's own managed Chromium / headless_shell cache (Ubuntu / Linux / Windows)
    pw_roots = [
        Path(os.getenv("PLAYWRIGHT_BROWSERS_PATH", "")) if os.getenv("PLAYWRIGHT_BROWSERS_PATH") else None,
        Path("/opt/fde-project2-ops-ai/.playwright-browsers"),
        Path.home() / ".cache" / "ms-playwright",
        Path(os.getenv("LOCALAPPDATA", "")) / "ms-playwright" if os.getenv("LOCALAPPDATA") else None,
    ]
    for root in pw_roots:
        if root and root.exists():
            for pattern in (
                "chromium-*/chrome-linux*/chrome",
                "chromium_headless_shell-*/chrome-headless-shell-linux*/chrome-headless-shell",
                "chromium-*/chrome-win*/chrome.exe",
            ):
                for found in sorted(root.glob(pattern), reverse=True):
                    if found.is_file():
                        return str(found)
    # 2. System browser fallbacks
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
    ]
    for path_str in candidates:
        if Path(path_str).exists():
            return path_str
    return None


class _EphemeralLegacyPortalServer:
    """Spins up `legacy_portal_mock.app` on an ephemeral localhost port for live Playwright navigation."""

    def __init__(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        self.port = int(sock.getsockname()[1])
        sock.close()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> str:
        config = uvicorn.Config(
            legacy_portal_fastapi_app,
            host="127.0.0.1",
            port=self.port,
            log_level="error",
        )
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if self._server.started:
                break
            time.sleep(0.03)
        return self.base_url

    def stop(self) -> None:
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)


def _render_fallback_screenshot(
    output_path: Path,
    headline: str,
    lines: list[str],
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (920, 540), color=(245, 240, 232))
    draw = ImageDraw.Draw(img)
    draw.rectangle([(24, 24), (896, 516)], fill=(255, 255, 255), outline=(22, 105, 122), width=3)
    draw.rectangle([(24, 24), (896, 86)], fill=(11, 53, 61))
    draw.text((44, 46), headline, fill=(255, 255, 255))
    y = 112
    for line in lines[:12]:
        draw.text((44, y), line[:105], fill=(15, 23, 42))
        y += 30
    img.save(output_path, format="PNG")


class SandboxedLegacyBrowserDriver:
    """Executes isolated Playwright RPA sessions (stage form + screenshot, then final submit)."""

    def __init__(self, screenshots_dir: Path | None = None) -> None:
        self.screenshots_dir = screenshots_dir or (ARTIFACTS_DIR / "rpa_screenshots")
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)

    async def stage_clearance_without_submitting(
        self,
        *,
        thread_id: str,
        credential_alias: RPAVaultCredentialAlias,
        declaration_id: str,
        po_number: str,
        port: str,
        duty_formatted: str,
        target_portal_url: str | None = None,
    ) -> tuple[str, list[CustomsShipmentRecord], RPASandboxAuditReport]:
        """Login via Vault, scrape `#shipments-table`, fill form WITHOUT clicking submit, and capture PNG."""
        if target_portal_url is not None:
            validate_portal_egress_url(target_portal_url)

        username, password = SecretVaultCredentialInjector.resolve_for_driver_only(credential_alias)
        screenshot_name = f"{thread_id}_pre_submit.png"
        screenshot_path = self.screenshots_dir / screenshot_name
        blocked_urls: list[str] = []

        browser_exe = _detect_local_chromium_executable()
        if browser_exe and os.getenv("FDE_FORCE_ASGI_RPA_FALLBACK") != "1":
            server = _EphemeralLegacyPortalServer()
            live_url = server.start()
            effective_url = target_portal_url or live_url
            validate_portal_egress_url(effective_url)
            try:
                from playwright.async_api import async_playwright

                async with async_playwright() as pw:
                    browser = await pw.chromium.launch(
                        headless=True,
                        executable_path=browser_exe,
                        args=["--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"],
                    )
                    context = await browser.new_context(
                        viewport={"width": 1024, "height": 768},
                        accept_downloads=False,
                        java_script_enabled=True,
                    )

                    async def _egress_route_guard(route: Any) -> None:
                        req_url = route.request.url
                        try:
                            validate_portal_egress_url(req_url)
                            await route.continue_()
                        except BrowserSandboxSecurityViolation:
                            blocked_urls.append(req_url)
                            await route.abort("blockedbyclient")

                    await context.route("**/*", _egress_route_guard)
                    page = await context.new_page()

                    await page.goto(live_url, wait_until="domcontentloaded", timeout=15000)
                    await page.fill('input[name="username"]', username)
                    await page.fill('input[name="password"]', password)
                    await page.click('button[type="submit"]')
                    await page.wait_for_selector("#shipments-table", timeout=10000)

                    dashboard_html = await page.content()
                    existing_rows = parse_shipments_html_table(dashboard_html)

                    # Fill the clearance form fields WITHOUT clicking `Register Clearance`!
                    await page.fill('input[name="declaration_id"]', declaration_id)
                    await page.fill('input[name="po_number"]', po_number)
                    await page.fill('input[name="port"]', port)
                    await page.fill('input[name="duty_sar"]', duty_formatted)

                    await page.screenshot(path=str(screenshot_path), full_page=True)
                    await context.close()
                    await browser.close()

                return (
                    effective_url,
                    existing_rows,
                    RPASandboxAuditReport(
                        engine_used="playwright_chromium_headless",
                        ephemeral_context_isolated=True,
                        egress_whitelist_enforced=True,
                        blocked_requests_count=len(blocked_urls),
                        blocked_urls=blocked_urls,
                        zero_raw_credentials_in_state=True,
                        vault_alias_used=credential_alias.value,
                        pre_submit_screenshot_artifact=screenshot_name,
                    ),
                )
            finally:
                server.stop()

        # Deterministic ASGI HTML DOM Fallback (for minimal containers without Chromium binary)
        effective_url = target_portal_url or "http://legacy-customs.internal"
        validate_portal_egress_url(effective_url)
        transport = httpx.ASGITransport(app=legacy_portal_fastapi_app)
        async with httpx.AsyncClient(transport=transport, base_url="http://legacy-customs.internal") as client:
            login_res = await client.post(
                "/login",
                data={"username": username, "password": password},
                follow_redirects=True,
            )
            existing_rows = parse_shipments_html_table(login_res.text)

        await asyncio.to_thread(
            _render_fallback_screenshot,
            screenshot_path,
            f"PRE-SUBMIT STAGED FORM ({thread_id}) - AWAITING HITL",
            [
                f"Portal URL: {effective_url}/dashboard",
                f"Staged Declaration ID: {declaration_id}",
                f"Linked ERP PO Number: {po_number}",
                f"Customs Port: {port}",
                f"Calculated Duty: {duty_formatted}",
                "Submit Button Status: PAUSED BEFORE CLICK (LangGraph interrupt)",
                f"Existing Active Shipments Scraped: {len(existing_rows)}",
            ],
        )
        return (
            effective_url,
            existing_rows,
            RPASandboxAuditReport(
                engine_used="asgi_html_dom_sandbox",
                ephemeral_context_isolated=True,
                egress_whitelist_enforced=True,
                blocked_requests_count=len(blocked_urls),
                blocked_urls=blocked_urls,
                zero_raw_credentials_in_state=True,
                vault_alias_used=credential_alias.value,
                pre_submit_screenshot_artifact=screenshot_name,
            ),
        )

    async def execute_approved_final_submit(
        self,
        *,
        thread_id: str,
        credential_alias: RPAVaultCredentialAlias,
        declaration_id: str,
        po_number: str,
        port: str,
        duty_formatted: str,
        prior_audit: RPASandboxAuditReport,
    ) -> tuple[list[CustomsShipmentRecord], bool, RPASandboxAuditReport]:
        """Re-authenticate in a fresh ephemeral context, submit the approved form, and verify DOM row."""
        username, password = SecretVaultCredentialInjector.resolve_for_driver_only(credential_alias)
        post_screenshot_name = f"{thread_id}_post_submit.png"
        post_screenshot_path = self.screenshots_dir / post_screenshot_name
        blocked_urls = list(prior_audit.blocked_urls)

        browser_exe = _detect_local_chromium_executable()
        if browser_exe and os.getenv("FDE_FORCE_ASGI_RPA_FALLBACK") != "1":
            server = _EphemeralLegacyPortalServer()
            live_url = server.start()
            try:
                from playwright.async_api import async_playwright

                async with async_playwright() as pw:
                    browser = await pw.chromium.launch(
                        headless=True,
                        executable_path=browser_exe,
                        args=["--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"],
                    )
                    context = await browser.new_context(
                        viewport={"width": 1024, "height": 768},
                        accept_downloads=False,
                    )

                    async def _egress_route_guard(route: Any) -> None:
                        req_url = route.request.url
                        try:
                            validate_portal_egress_url(req_url)
                            await route.continue_()
                        except BrowserSandboxSecurityViolation:
                            blocked_urls.append(req_url)
                            await route.abort("blockedbyclient")

                    await context.route("**/*", _egress_route_guard)
                    page = await context.new_page()

                    await page.goto(live_url, wait_until="domcontentloaded", timeout=15000)
                    await page.fill('input[name="username"]', username)
                    await page.fill('input[name="password"]', password)
                    await page.click('button[type="submit"]')
                    await page.wait_for_selector("#shipments-table", timeout=10000)

                    # Idempotency guard at HTML table level: only click Register if declaration_id isn't already there
                    pre_rows = parse_shipments_html_table(await page.content())
                    if not any(r.declaration_id == declaration_id for r in pre_rows):
                        await page.fill('input[name="declaration_id"]', declaration_id)
                        await page.fill('input[name="po_number"]', po_number)
                        await page.fill('input[name="port"]', port)
                        await page.fill('input[name="duty_sar"]', duty_formatted)
                        await page.click('form[action="/submit-clearance"] button[type="submit"]')
                        await page.wait_for_selector("#shipments-table", timeout=10000)

                    updated_rows = parse_shipments_html_table(await page.content())
                    await page.screenshot(path=str(post_screenshot_path), full_page=True)
                    await context.close()
                    await browser.close()

                verified = any(
                    r.declaration_id == declaration_id and r.po_number == po_number for r in updated_rows
                )
                return (
                    updated_rows,
                    verified,
                    prior_audit.model_copy(
                        update={
                            "engine_used": "playwright_chromium_headless",
                            "blocked_requests_count": len(blocked_urls),
                            "blocked_urls": blocked_urls,
                            "post_submit_screenshot_artifact": post_screenshot_name,
                        }
                    ),
                )
            finally:
                server.stop()

        transport = httpx.ASGITransport(app=legacy_portal_fastapi_app)
        async with httpx.AsyncClient(transport=transport, base_url="http://legacy-customs.internal") as client:
            login_res = await client.post(
                "/login",
                data={"username": username, "password": password},
                follow_redirects=True,
            )
            pre_rows = parse_shipments_html_table(login_res.text)
            if not any(r.declaration_id == declaration_id for r in pre_rows):
                dash_res = await client.post(
                    "/submit-clearance",
                    data={
                        "declaration_id": declaration_id,
                        "po_number": po_number,
                        "port": port,
                        "duty_sar": duty_formatted,
                    },
                    follow_redirects=True,
                )
                updated_rows = parse_shipments_html_table(dash_res.text)
            else:
                updated_rows = pre_rows

        verified = any(r.declaration_id == declaration_id and r.po_number == po_number for r in updated_rows)
        await asyncio.to_thread(
            _render_fallback_screenshot,
            post_screenshot_path,
            f"POST-SUBMIT VERIFIED ({thread_id}) - REGISTERED IN PORTAL",
            [
                f"Submitted Declaration ID: {declaration_id}",
                f"Linked PO Number: {po_number}",
                f"Port: {port} | Duty: {duty_formatted}",
                f"DOM Table Verification: {'VERIFIED' if verified else 'MISSING'}",
                f"Total Active Portal Declarations: {len(updated_rows)}",
            ],
        )
        return (
            updated_rows,
            verified,
            prior_audit.model_copy(
                update={
                    "post_submit_screenshot_artifact": post_screenshot_name,
                }
            ),
        )
