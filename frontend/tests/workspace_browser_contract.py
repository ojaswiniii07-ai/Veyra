"""Synthetic browser contract only: actual built UI, mocked HTTP JSON, one generated grey pixel.

From the repo root, with Python Playwright and an existing Chromium installation:
  python frontend/tests/workspace_browser_contract.py --chrome /path/to/chrome

The only HTTP listener is an ephemeral loopback static server. No app/backend imports, study
files, database, object store, model bundle, credentials, or provider calls are involved.
"""

import argparse
import asyncio
import base64
import json
import re
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
from uuid import UUID

from playwright.async_api import async_playwright, expect


ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / 'frontend/dist'
LIGHT = ROOT / 'app/workspace_ui'
API = '/api/v1/analyze'
GEMMA = 'google/gemma-4-31b-it:free'
MODEL = dict(model_version='veyra-test-browser-contract', validation_status='development_only', test_model=True)
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAAAAAA6fptVAAAACklEQVR4nGOoBwAAgQCA05RTSgAAAABJRU5ErkJggg==')
FILE = {'name': 'synthetic-pixel.png', 'mimeType': 'image/png', 'buffer': PNG}


def readiness(ready=False, live=False):
    provenance = MODEL if ready else dict(model_version=None, validation_status=None, test_model=False)
    return dict(**provenance, ready=ready, model_ready=ready, storage_ready=True, database_ready=True,
                live_opt_in_available=live, model_note='Synthetic status: ' + ('ready.' if ready else 'release missing.'))


def report(n, source, model=None):
    prediction = dict(**MODEL, decision='uncertain_review', probability=n / 10, uncertain=True,
                      ood_flag=False, supported_range=True, quality_ok=True, findings=[])
    explanation = dict(source=source, text=f'Synthetic explanation {n}.', disclaimer='Browser fixture only.')
    if source == 'template' or model is not None:
        explanation['model'] = model  # Historical LLM fixture deliberately omits the field entirely.
    return dict(**MODEL, id=str(UUID(int=n)), xray_id=str(UUID(int=100+n)), research_only=True,
                created_at=f'2025-01-0{n}T12:00:00Z', prediction=prediction, explanation=explanation)


def asset(path):
    fixed = {'/clinical': DIST / 'index.html', '/favicon.svg': DIST / 'favicon.svg',
             '/ui/': LIGHT / 'index.html', '/ui/workspace.js': LIGHT / 'workspace.js',
             '/ui/workspace.css': LIGHT / 'workspace.css'}
    if re.fullmatch(r'/assets/[\w.-]+\.(?:js|css)', path):
        return DIST / path.lstrip('/')
    return fixed.get(path)


@contextmanager
def static_site():
    class Static(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            file = asset(urlsplit(self.path).path)
            if not file or not file.is_file():
                return self.send_error(404)
            types = {'.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml'}
            data = file.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', types[file.suffix])
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with ThreadingHTTPServer(('127.0.0.1', 0), Static) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}'
        finally:
            server.shutdown()
            thread.join()


class Gate:
    """Hold an HTTP response until the test has inspected the still-pending browser action."""

    def __init__(self):
        self.seen, self.release = asyncio.Event(), asyncio.Event()

    async def pause(self):
        self.seen.set()
        await self.release.wait()

    async def wait(self, name):
        try:
            await asyncio.wait_for(self.seen.wait(), timeout=6)
        except asyncio.TimeoutError:
            raise AssertionError(f'Expected a fresh {name} request after clicking Analyze') from None


class SyntheticAPI:
    def __init__(self, origin):
        self.origin = origin
        self.status = readiness()
        # One historical LLM name explicitly differs; the older report has no model field at all.
        self.history = [report(2, 'llm', 'synthetic/other-model'), report(1, 'llm')]
        self.trace, self.uploads, self.unexpected = [], [], []
        self.status_gate = self.upload_gate = self.next_report = None

    async def route(self, route):
        req = route.request
        url = urlsplit(req.url)
        path = url.path
        same_site = f'{url.scheme}://{url.netloc}' == self.origin
        # Deny off-origin traffic BEFORE it can leave Chromium. Only this test's fixtures may
        # receive image bytes; even a GET with a body/query or an unrecognized path is an error.
        if same_site and not url.query and req.method == 'GET' and req.post_data_buffer is None:
            if asset(path):
                return await route.continue_()
            if path == '/':  # Lightweight client's API-prefix discovery.
                return await route.fulfill(json={'api_v1': '/api/v1'})
            if path == API + '/status':
                self.trace.append('status')
                payload = self.status
                if self.status_gate:
                    await self.status_gate.pause()
                return await route.fulfill(json=payload)
            if path == API + '/history':
                return await route.fulfill(json=[dict(**MODEL, id=r['id'], created_at=r['created_at'],
                                                      decision=r['prediction']['decision']) for r in self.history])
            for r in self.history:
                if path == f"{API}/{r['id']}":
                    return await route.fulfill(json=r)
        if same_site and not url.query and req.method == 'POST' and path == API:
            self.trace.append('POST')
            self.uploads.append((req.headers, req.post_data_buffer))
            saved = self.next_report
            if saved is not None:
                if self.upload_gate:
                    await self.upload_gate.pause()
                self.history.insert(0, saved)
                return await route.fulfill(status=201, json=saved)
        self.unexpected.append(f'{req.method} {path}' if same_site else 'off-origin HTTP request')
        await route.abort('blockedbyclient')

    async def block_socket(self, socket):
        self.unexpected.append('WebSocket request')
        await socket.close()  # Never connect to a real WebSocket server.


async def assert_output(page, saved):
    heading, data, explanation = (page.locator('#' + id_) for id_ in
                                  ('model-data-title', 'model-data-json', 'explanation-title'))
    await expect(heading).to_be_visible()
    await expect(heading).to_contain_text(re.compile('model|prediction', re.I))
    disclosure = page.locator('details:not([open])').filter(has=data)
    if await disclosure.count():
        await disclosure.locator('summary').click()  # Raw JSON may be behind a native disclosure.
    await expect(data).to_be_visible()
    await expect(explanation).to_be_visible()
    order = await page.locator('#model-data-title, #model-data-json, #explanation-title').evaluate_all(
        '(elements) => elements.map(el => el.id)')
    assert order == ['model-data-title', 'model-data-json', 'explanation-title'], order
    assert json.loads(await data.inner_text()) == saved['prediction'], 'Show just the saved prediction, not the report envelope'
    e = saved['explanation']
    await expect(page.locator('#source')).to_be_visible()
    await expect(page.locator('#source')).to_have_text(e['source'])  # Keep the raw source distinct from the display label.
    await expect(page.get_by_text(e['text'], exact=True)).to_be_visible()
    title = (await explanation.inner_text()).casefold()
    # Include nearby attribution, but never match the intake form's Gemma opt-in label.
    section = (await explanation.locator('xpath=ancestor::section[1]').inner_text()).casefold()
    denied = re.compile(r'\b(?:not|no|without) (?:from |by )?gemma\b|\bgemma\b[^.\n]{0,36}\bnot\b')
    if e.get('model') == GEMMA and e['source'] == 'llm':
        assert 'gemma' in title and not denied.search(title), f'Known Gemma result mislabeled: {title!r}'
    elif e['source'] == 'template':
        assert 'template' in title and ('gemma' not in section or denied.search(section)), 'Template attributed to Gemma'
    else:
        assert 'gemma' not in title, f'Historical model attributed to Gemma: {title!r}'
        assert 'gemma' not in section or denied.search(section), 'Historical attribution assumes Gemma'


async def submit(page, api, status, saved=None, *, explain=False):
    """A real double click, with both network stages held independently (no timing sleeps)."""
    button = page.locator('#submit')
    preflight = api.status_gate = Gate()
    upload = api.upload_gate = Gate()
    api.status, api.next_report = status, saved
    start, count = len(api.trace), len(api.uploads)
    try:
        await button.dblclick()
        await preflight.wait('readiness GET')
        await expect(button).to_be_disabled()
        assert api.trace[start:] == ['status'] and len(api.uploads) == count, 'Bytes sent before fresh readiness'
        preflight.release.set()
        if saved is None:
            await expect(button).to_be_enabled()  # Verify the final no-upload note, not progress copy.
            no_upload = re.compile(r"(?:\bno\b|\bnot\b|nothing|n['’]t).{0,55}(?:upload|sent|send)|"
                                   r'(?:stay|remain|kept).{0,30}(?:device|local)', re.I | re.S)
            await expect(page.locator('#message')).to_contain_text(no_upload)
            await expect(page.locator('#message')).to_contain_text(status['model_note'])
            assert await page.locator('#image').evaluate('el => el.files[0]?.name') == FILE['name']
            await expect(page.locator('#consent')).to_be_checked()
        else:
            await upload.wait('analysis POST')
            await expect(button).to_be_disabled()
            headers, body = api.uploads[-1]
            assert body == PNG and headers.get('content-type') == 'image/png'
            assert headers.get('x-veyra-research') == 'deidentified'
            assert headers.get('x-veyra-explain') == ('allow' if explain else None)
            upload.release.set()
            await expect(page.locator('#message')).to_contain_text('Report saved.')
            await assert_output(page, saved)
        await expect(button).to_be_enabled()
        expected = ['status', 'POST'] if saved else ['status']
        assert api.trace[start:] == expected and len(api.uploads) == count + bool(saved), api.trace[start:]
    finally:
        preflight.release.set()
        upload.release.set()
        api.status_gate = api.upload_gate = api.next_report = None


async def exercise(browser, origin, path):
    api = SyntheticAPI(origin)
    async with await browser.new_context(service_workers='block', reduced_motion='reduce') as context:
        await context.route('**/*', api.route)
        await context.route_web_socket('**/*', api.block_socket)
        page = await context.new_page()
        faults = []
        page.on('pageerror', lambda exc: faults.append(str(exc)))
        await page.goto(origin + path)
        await expect(page.locator('#readiness')).to_contain_text(api.status['model_note'])
        picker, consent, button = (page.locator('#' + id_) for id_ in ('image', 'consent', 'submit'))
        await expect(button).to_be_enabled()
        await button.click()  # No file.
        await picker.set_input_files(FILE)
        await expect(consent).not_to_be_checked()
        await button.click()  # File, but no consent.
        assert not api.uploads, 'Missing file or consent must never upload'
        await consent.check()
        await submit(page, api, readiness())  # Missing release: no bytes and the chosen file survives.

        # Cached status was NOT ready. The same file can now complete after an explicit click;
        # newly available live permission is not user opt-in.
        await consent.check()
        await submit(page, api, readiness(True, True), report(3, 'template'))

        # Repeat the negative consent control while readiness is positive: the missing-release
        # branch must not be what prevented an unauthorized upload above.
        await button.click()  # Successful save cleared the file.
        await picker.set_input_files(FILE)
        await expect(consent).not_to_be_checked()
        await button.click()
        assert len(api.uploads) == 1 and not api.unexpected, 'Consent is required even when ready'

        # With live explicitly checked: once still allowed, once revoked in the fresh GET.
        for n, still_allowed in [(4, True), (5, False)]:
            await picker.set_input_files(FILE)
            await consent.check()
            live = page.get_by_role('checkbox', name=re.compile(r'\bgemma\b', re.I))
            assert await live.evaluate("el => [...el.labels].some(label => /gemma/i.test(label.innerText))"), 'Name Gemma in the opt-in label'
            await live.check()
            saved = report(n, 'llm', GEMMA) if still_allowed else report(n, 'template')
            await submit(page, api, readiness(True, still_allowed), saved, explain=still_allowed)

        # Cached status WAS ready. A new missing release must also stop a real upload.
        await picker.set_input_files(FILE)
        await consent.check()
        await submit(page, api, readiness())

        # A new document discards the client's just-saved report. Reopen each from its read API,
        # including the genuinely model-less historical shape, with the release still missing.
        await page.reload()
        await expect(page.locator('#readiness')).to_contain_text(api.status['model_note'])
        rows = page.locator('#history button')
        await expect(rows).to_have_count(len(api.history))
        for i, saved in enumerate(api.history):
            async with page.expect_response(origin + API + '/' + saved['id']):
                await rows.nth(i).click()
            await expect(page.locator('#reference')).to_contain_text(saved['id'])
            await assert_output(page, saved)
        assert len(api.uploads) == 3 and not api.unexpected and not faults, (len(api.uploads), api.unexpected, faults)
    print(f'{path}: passed synthetic upload gating, live consent, save and history provenance.')


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ui', choices=['both', 'react', 'lightweight'], default='both')
    parser.add_argument('--chrome', help='Existing Chromium executable (default: Playwright-managed Chromium)')
    args = parser.parse_args()
    paths = {'both': ['/clinical', '/ui/'], 'react': ['/clinical'], 'lightweight': ['/ui/']}[args.ui]
    if '/clinical' in paths and not (DIST / 'index.html').is_file():
        parser.error('React dist is missing. Build the frontend first, or select --ui lightweight.')
    with static_site() as origin:
        async with async_playwright() as pw:
            async with await pw.chromium.launch(executable_path=args.chrome, headless=True) as browser:
                for path in paths:
                    await exercise(browser, origin, path)


if __name__ == '__main__':
    asyncio.run(main())
