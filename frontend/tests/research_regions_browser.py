"""Inline research-region contract: real Chromium, generated images, disposable HTTP fixtures.

After building frontend/, from the repository root:
  PYTHONPATH="$PWD/.local/integration-tools" .venv/bin/python frontend/tests/research_regions_browser.py \
    --chrome '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

No app, model, provider, stored images or credentials. Only the sibling harness's allowlisted
static assets reach its ephemeral loopback listener; analysis/history are fulfilled in memory.
"""

import argparse
import asyncio
import base64
import io
import json
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw
from playwright.async_api import async_playwright, expect

from workspace_browser_contract import API, DIST, SyntheticAPI, readiness, report, static_site


SIZE = (320, 160)  # Non-square on purpose: x and y use DIFFERENT native pixel scales.
AMBER = (245, 158, 11)
NO_ESTIMATE = re.compile(r'no usable region estimate', re.I)
NO_ORIGINAL = re.compile(r'original image.{0,80}not available', re.I | re.S)
NO_DECODE = re.compile(r'(?:could not|cannot|unable|failed|unavailable|not available)', re.I)
WARNING = 'TEST MODEL - NOT A REAL RESULT'
DEVELOPMENT = 'Development model, sealed test not evaluated'
ABSENT = object()


def specimen(seed):
    # An asymmetric grayscale pattern and unique origin fiducial; not an X-ray or a disk file.
    w, h = SIZE
    values = bytes(27 + (3*x + 7*y + seed*19 + (x//17)*(y//13)) % 166
                   for y in range(h) for x in range(w))
    image = Image.frombytes('L', SIZE, values).convert('RGB')
    image.putpixel((0, 0), (13, 61, 190 + seed))
    buf = io.BytesIO()
    image.save(buf, 'PNG')
    return {'name': f'synthetic-pattern-{seed}.png', 'mimeType': 'image/png', 'buffer': buf.getvalue()}


def finding(box, source='heatmap'):
    return {'source': source, 'box': box, 'confidence': None}


# Ground truth in pixels is hand specified independently of the normalized API fixtures.
FIRST = finding([.125, .25, .375, .625])
SECOND = finding([.625, .0625, .9375, .3125])
FIRST_PX, SECOND_PX = (40, 40, 120, 100), (200, 10, 300, 50)
INVALID = [None, {}, finding([.5, .55, .8, .9], 'detector'), finding([.3, .9, .1, .6]),
           finding([.6, .5, .6, .9]), finding([-.125, .75, .5, .975]), finding([.5, .55, 1.2, .95]),
           finding(['0.5', .5, .8, .9]), finding([False, .5, .8, .9]), finding([.5, .5, .8]),
           finding([.5, .5, .8, .9, .95])]
MIXED = [INVALID[0], FIRST, *INVALID[1:], SECOND]


def result(n, findings, decision='fracture_suspected'):
    saved = report(n, 'template')
    saved['created_at'] = f'2025-01-{n:02}T12:00:00Z'
    p = saved['prediction']
    p.update(decision=decision, probability=None if decision.startswith('rejected') else .76,
             uncertain=decision == 'uncertain_review', ood_flag=decision == 'rejected_ood')
    if findings is ABSENT:
        del p['findings']  # A historical/malformed shape, distinct from an empty list.
    else:
        p['findings'] = findings
    return saved


class RegionAPI(SyntheticAPI):
    """Inherit the exact-origin HTTP/static allowlist and deny-all WebSocket guard."""

    fail_next_save = False

    async def route(self, route):
        req = route.request
        if self.fail_next_save and req.method == 'POST' and req.url == self.origin + API:
            self.fail_next_save = False
            self.trace.append('POST')
            self.uploads.append((req.headers, req.post_data_buffer))
            return await route.fulfill(status=503, json={'detail': 'Synthetic save failure.'})
        return await super().route(route)


def png_export(page):
    return page.get_by_role('button', name=re.compile(r'(?:download|export).*(?:image|png|box|region)', re.I))


async def no_image(page, *, status=None, no_report=False):
    if no_report:
        await expect(page.locator('#reference')).to_be_hidden()
    if status:
        await expect(page.locator('#region-status')).to_be_visible()
        await expect(page.locator('#region-status')).to_contain_text(status)
    await expect(page.locator('#region-preview')).to_be_hidden()  # also permits no canvas in the DOM
    await expect(png_export(page)).to_be_hidden()


async def select(page, file):
    await page.locator('#image').set_input_files(file)
    await expect(page.locator('#consent')).not_to_be_checked()
    await no_image(page, no_report=True)


async def submit(page, api, file, saved):
    start, count = len(api.trace), len(api.uploads)
    api.next_report, api.fail_next_save = saved, saved is None
    await page.locator('#consent').check()
    await page.locator('#submit').click()
    await expect(page.locator('#message')).to_contain_text('Report saved.' if saved else 'Synthetic save failure.')
    if saved:
        await expect(page.locator('#reference')).to_contain_text(saved['id'])
    await expect(page.locator('#submit')).to_be_enabled()
    assert api.trace[start:start+2] == ['status', 'POST'], f'No fresh preflight: {api.trace[start:]}'
    assert len(api.uploads) == count + 1, 'Expected exactly one synthetic POST'
    headers, body = api.uploads[-1]
    assert body == file['buffer'] and headers.get('content-type') == 'image/png'
    assert headers.get('x-veyra-research') == 'deidentified' and 'x-veyra-explain' not in headers
    api.next_report = None


def check_pixels(png, file, rectangles, *, exported=False):
    """Read actual inline/downloaded PNG pixels, not DOM bounds or drawing-call arguments."""
    with Image.open(io.BytesIO(file['buffer'])) as img:
        original = img.convert('RGB')
    with Image.open(io.BytesIO(png)) as img:
        assert img.format == 'PNG', img.format
        rendered = img.convert('RGBA')
    w, h = SIZE
    if exported:
        # The labeled PNG can be wider than the image and may center it below several warnings.
        # Locate the ORIGINAL, not the page's CSS box or a hardcoded banner height/offset.
        anchor, px = (*original.getpixel((0, 0)), 255), rendered.load()
        anchors = [(x, y) for y in range(rendered.height) for x in range(rendered.width) if px[x, y] == anchor]
        assert len(anchors) == 1, f'Cannot locate the original unscaled image in the downloaded PNG: {anchors[:3]}'
        x, y = anchors[0]
        assert y > 0 and x+w <= rendered.width and y+h <= rendered.height, 'Missing test-model banner or cropped export'
        banner = rendered.crop((0, 0, rendered.width, y)).convert('L')
        dark, light = banner.getextrema()
        assert light - dark > 80, 'Provenance banner is blank'
        rendered = rendered.crop((x, y, x+w, y+h))
    assert rendered.size == original.size == SIZE, 'Inline preview must use the source raster without an export banner'
    assert rendered.getchannel('A').getextrema() == (255, 255), 'Opaque source pixels were lost'
    rgb = rendered.convert('RGB')
    allowed = Image.new('L', SIZE)
    outline = ImageDraw.Draw(allowed)
    for x0, y0, x1, y1 in rectangles:
        # Allow antialiasing / a thin contrast stroke; require amber at each side, not merely
        # "some orange somewhere". Quarter/midpoints exercise both axes on both polygons.
        for k in (1, 2, 3):
            x, y = x0 + (x1-x0)*k//4, y0 + (y1-y0)*k//4
            for sx, sy in ((x0, y), (x1, y), (x, y0), (x, y1)):
                sample = rgb.crop((sx-2, sy-2, sx+3, sy+3))
                assert AMBER in (color for _, color in sample.getcolors()), f'Expected an amber outline at {(sx, sy)}'
        outline.rectangle((x0-4, y0-4, x1+4, y1+4), outline=255, width=9)
    # Includes the wrong W-for-H / xywh / swapped coordinates, rectangle interiors, and the
    # areas from non-heatmap, coerced, clamped, reversed or malformed entries. No tint/banner.
    diff = ImageChops.difference(rgb, original)
    diff.paste((0, 0, 0), mask=allowed)
    assert diff.getbbox() is None, f'Unexpected marks or wrong source image outside valid outlines: {diff.getbbox()}'


async def inline_pixels(page, file, rectangles):
    canvas = page.locator('canvas#region-preview')
    await expect(canvas).to_be_visible()
    url = await canvas.evaluate("el => el.toDataURL('image/png')")
    check_pixels(base64.b64decode(url.split(',', 1)[1], validate=True), file, rectangles)


async def download(page, button):
    async with page.expect_download() as pending:
        await button.click()
    item = await pending.value
    assert await item.failure() is None, 'Could not finish the fixture download'
    return Path(await item.path()).read_bytes()  # Playwright removes temp artifacts on context close.


async def detail_button(page, api, saved):
    buttons = page.locator('#history button')
    await expect(buttons).to_have_count(len(api.history))
    i = next(i for i, r in enumerate(api.history) if r['id'] == saved['id'])
    return buttons.nth(i)


async def open_history(page, api, saved):
    button = await detail_button(page, api, saved)
    async with page.expect_response(api.origin + API + '/' + saved['id']):
        await button.click()
    await expect(page.locator('#message')).to_contain_text('Opened saved report.')
    await expect(page.locator('#reference')).to_contain_text(saved['id'])
    await no_image(page, status=NO_ORIGINAL)


async def arm_gate(page, detail_url=None):
    # Hold ONE genuine decoded bitmap (or parsed fixture history response) immediately before
    # the UI receives it. Subsequent requests/decodes run normally. No fake image or sleep.
    await page.evaluate('''url => {
      const obj = url ? Response.prototype : window, key = url ? 'json' : 'createImageBitmap';
      const native = obj[key]; let release;
      const pending = new Promise(resolve => { release = resolve });
      const gate = window.__regionTestGate = {seen: false, release};
      obj[key] = async function(...args) {
        if (url ? this.url !== url : !(args[0] instanceof Blob)) return native.apply(this, args);
        obj[key] = native;
        const value = await native.apply(this, args);
        gate.seen = true;
        await pending;
        return value;
      };
    }''', detail_url)


async def gate_seen(page):
    await page.wait_for_function('window.__regionTestGate.seen', timeout=5000)


async def release_gate(page):
    # Deliver the stale success, flush its promise handlers and allow a frame for DOM updates.
    await page.evaluate('''async () => { window.__regionTestGate.release();
      await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))) }''')


async def exercise(browser, origin, path):
    a, b = specimen(1), specimen(2)
    history, positive = result(1, [FIRST]), result(2, MIXED)
    api = RegionAPI(origin)
    api.status, api.history = readiness(True), [history]
    async with await browser.new_context(service_workers='block', reduced_motion='reduce') as context:
        await context.route('**/*', api.route)
        await context.route_web_socket('**/*', api.block_socket)
        page = await context.new_page()
        faults = []
        page.on('pageerror', lambda error: faults.append(str(error)))
        await page.goto(origin + path)
        await expect(page.locator('#readiness')).to_contain_text(api.status['model_note'])

        # Selection/consent and a freshly failed preflight must not become a local prediction.
        await select(page, a)
        await page.locator('#submit').click()
        await expect(page.locator('#consent')).to_be_focused()
        api.status = readiness(False)
        await page.locator('#consent').check()
        await page.locator('#submit').click()
        await expect(page.locator('#message')).to_contain_text('Nothing was uploaded or saved.')
        assert not api.uploads, 'An unconsented or not-ready file escaped the gate'
        await no_image(page, no_report=True)

        api.status = readiness(True)
        await submit(page, api, a, positive)
        await inline_pixels(page, a, [FIRST_PX, SECOND_PX])
        await expect(page.locator('#region-status')).to_contain_text(re.compile('estimate|weak saliency', re.I))
        await expect(page.locator('#report-provenance')).to_contain_text(WARNING)
        await expect(page.locator('#report-provenance')).to_contain_text(DEVELOPMENT)
        await expect(page.locator('#source')).to_have_text('template')
        assert json.loads(await page.locator('#model-data-json').text_content()) == positive['prediction']
        if path == '/clinical':
            check_pixels(await download(page, png_export(page)), a, [FIRST_PX, SECOND_PX], exported=True)
            text = (await download(page, page.get_by_role('button', name='Download saved report'))).decode()
            for token in (positive['id'], positive['model_version'], WARNING, DEVELOPMENT, positive['explanation']['disclaimer']):
                assert token in text, f'Missing saved-report provenance in text export: {token}'

        # Even the SAME saved report must lose its local raster when reopened with B selected.
        await select(page, b)
        await open_history(page, api, positive)
        assert len(api.uploads) == 1
        await submit(page, api, b, None)  # A failed save must not paint either file or an old report.
        await no_image(page, no_report=True)

        # A late history success cannot resurrect a report after another selection.
        await arm_gate(page, origin + API + '/' + history['id'])
        await (await detail_button(page, api, history)).click()
        await gate_seen(page)
        await select(page, a)
        await release_gate(page)
        await no_image(page, no_report=True)

        # Hold A after native decode, save B with a DIFFERENT box, then release A last.
        await arm_gate(page)
        await submit(page, api, a, result(3, [FIRST]))
        await gate_seen(page)
        await no_image(page)
        await select(page, b)
        replacement = result(4, [SECOND])
        await submit(page, api, b, replacement)
        await inline_pixels(page, b, [SECOND_PX])
        await release_gate(page)
        await expect(page.locator('#reference')).to_contain_text(replacement['id'])
        await inline_pixels(page, b, [SECOND_PX])

        # Invalidate an in-flight local decode by reopening that very ID from history instead.
        await select(page, a)
        await arm_gate(page)
        held = result(5, [FIRST])
        await submit(page, api, a, held)
        await gate_seen(page)
        await open_history(page, api, held)
        await release_gate(page)
        await no_image(page, status=NO_ORIGINAL)

        cases = [('fracture_suspected', findings) for findings in (INVALID, [], ABSENT)]
        cases += [(decision, [FIRST]) for decision in ('no_fracture_detected', 'uncertain_review',
                                                       'rejected_ood', 'rejected_invalid', 'unknown')]
        for n, (decision, findings) in enumerate(cases, 6):
            await select(page, a)
            await submit(page, api, a, result(n, findings, decision))
            await no_image(page, status=NO_ESTIMATE)

        # A fake successful fixture report does not make an undecodable file usable locally.
        broken = {**a, 'name': 'synthetic-truncated.png', 'buffer': a['buffer'][:20]}
        await select(page, broken)
        await submit(page, api, broken, result(14, [FIRST]))
        await no_image(page, status=NO_DECODE)
        assert not api.unexpected and not faults, (api.unexpected, faults)
    print(f'{path}: native pixels, region gating, provenance, history and stale completions passed.')


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chrome', help='Existing Chromium executable (default: Playwright-managed)')
    parser.add_argument('--ui', choices=('both', 'react', 'lightweight'), default='both')
    args = parser.parse_args()
    paths = {'both': ['/clinical', '/ui/'], 'react': ['/clinical'], 'lightweight': ['/ui/']}[args.ui]
    if '/clinical' in paths and not (DIST / 'index.html').is_file():
        parser.error('Build frontend/ first, or select --ui lightweight.')
    with static_site() as origin:
        async with async_playwright() as pw:
            async with await pw.chromium.launch(executable_path=args.chrome, headless=True, args=[
                '--no-proxy-server', '--disable-background-networking',
                '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
            ]) as browser:
                for path in paths:
                    await exercise(browser, origin, path)


if __name__ == '__main__':
    asyncio.run(main())
