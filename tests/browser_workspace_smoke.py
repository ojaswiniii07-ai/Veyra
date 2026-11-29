"""Optional real Chromium + disposable SQL smoke; see docs/workspace.md. No deployment fixtures are written."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def run(command, *, env=None):
    q = subprocess.run([str(x) for x in command], env=env, cwd=ROOT, capture_output=True, timeout=55)
    if q.returncode:
        # Never echo environment, DSNs, subprocess logs or connection errors.
        raise RuntimeError(f'{Path(str(command[0])).name} exited {q.returncode}')


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def fresh_database(root, pg_bin):
    if not pg_bin:
        yield 'sqlite:///' + str(root/'disposable.db'); return
    port = free_port(); cluster = root/'pg'; sockets = root/'s'; sockets.mkdir(mode=0o700)
    run([pg_bin/'initdb', '-D', cluster, '-A', 'trust', '-U', 'fixture', '--no-locale', '--encoding=UTF8'])
    # Private 0700 socket directory, no TCP listener and no connection to the user's database.
    run([pg_bin/'pg_ctl','-D',cluster,'-l',root/'pg.log','-o',f"-h '' -k '{sockets}' -p {port}",'-w','start'])
    try:
        from sqlalchemy.engine import URL
        yield URL.create('postgresql+psycopg2', username='fixture',database='postgres',query={'host':str(sockets),'port':str(port)}).render_as_string(hide_password=False)
    finally:
        run([pg_bin/'pg_ctl','-D',cluster,'-m','fast','-w','stop'])


@contextlib.contextmanager
def site():
    import uvicorn
    from app.main import app
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.listen(16)
        server=uvicorn.Server(uvicorn.Config(app,log_level='error',access_log=False,proxy_headers=False,timeout_graceful_shutdown=5))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);thread.start()
        try:
            import time
            deadline=time.monotonic()+12
            while not server.started and thread.is_alive() and time.monotonic()<deadline:time.sleep(.05)
            if not server.started:raise RuntimeError('Disposable test server did not start')
            yield f'http://127.0.0.1:{port}/ui/'
        finally:
            server.should_exit=True;thread.join(10)
            if thread.is_alive():raise RuntimeError('Disposable test server did not stop')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--ui', choices=['react','lightweight'], default='react');parser.add_argument('--image-format', choices=['png','jpeg'], default='png');parser.add_argument('--pg-bin',type=Path);parser.add_argument('--chrome');parser.add_argument('--receipt',type=Path);args=parser.parse_args()
    from playwright.sync_api import sync_playwright, expect
    # A short parent path also works with macOS's Unix socket path limit.
    with tempfile.TemporaryDirectory(dir='/tmp',prefix='veyra-e2e-') as temp:
        root=Path(temp);checks=[]
        with fresh_database(root,args.pg_bin) as url:
            os.environ.update(DATABASE_URL=url,LOCAL_STORAGE_DIR=str(root/'objects'),STORAGE_PROVIDER='local',VEYRA=str(ROOT),API_V1_PREFIX='/api/v1',
                              APP_ENV='development',VEYRA_AUTH_MODE='local',VEYRA_LIVE_EXPLANATIONS='0',VEYRA_FROZEN_BUNDLE=str(root/'missing'),PYTHON_DOTENV_DISABLED='1')
            run([sys.executable,'-m','alembic','upgrade','head']); checks.append('fresh Alembic migration')
            from app.database import engine
            from app.models import AIAnalysis, Xray
            from sqlalchemy import inspect, select
            from sqlalchemy.orm import Session
            from workspace_fixtures import synthetic_png, synthetic_adapter
            from unittest.mock import patch
            from ml.scripts import llm_report
            from PIL import Image
            pixels = synthetic_png()
            if args.image_format == 'jpeg':
                with Image.open(io.BytesIO(pixels)) as img, io.BytesIO() as buf:
                    img.save(buf, format='JPEG'); pixels = buf.getvalue()
            mime = 'image/' + args.image_format
            filename = 'fixture-never-persist-name.' + args.image_format
            selected = {'name': filename, 'mimeType': mime, 'buffer': pixels}
            blocked=[]; errors=[]; uploads=[]; fixture_origin=None
            with sync_playwright() as pw, patch.object(llm_report,'explain',side_effect=AssertionError('unexpected external explanation')) as external:
                browser=pw.chromium.launch(executable_path=args.chrome,headless=True);ctx=browser.new_context(viewport={'width':1000,'height':860},service_workers='block');page=ctx.new_page();page.on('pageerror',lambda e:errors.append(type(e).__name__))
                def guard(route):
                    if fixture_origin is None or not route.request.url.startswith(fixture_origin+'/'):
                        blocked.append(True);route.abort();return
                    if route.request.method=='POST' and route.request.url.endswith('/api/v1/analyze'):
                        uploads.append((route.request.headers.get('content-type'), route.request.headers.get('x-veyra-research'), route.request.post_data_buffer))
                    route.continue_()
                ctx.route('**/*',guard)
                # Only the weight loader is a test fixture; the HTTP server, image decoder, Torch path,
                # explanation validator, storage, SQL and browser are the actual application code.
                with synthetic_adapter(with_boxes=True), site() as address:
                    fixture_origin = address.removesuffix('/ui/')
                    target=address.removesuffix('/ui/')+'/clinical' if args.ui=='react' else address
                    status_url = '**/api/v1/analyze/status'
                    page.route(status_url, lambda route: route.fulfill(status=502, content_type='text/plain', body='Bad Gateway'))
                    page.goto(target)
                    if args.ui=='react': expect(page.locator('meta[name=veyra-api-contract]')).to_have_count(1)
                    expect(page.locator('#readiness')).to_contain_text('Workspace')
                    picker = page.locator('#image'); submit = page.locator('#submit')
                    expect(picker).to_be_visible(); expect(picker).to_be_enabled()
                    picker.set_input_files({'name':'wrong.txt','mimeType':'text/plain','buffer':b'not an image'})
                    expect(page.locator('#image-error')).to_contain_text('PNG or JPEG'); expect(picker).to_have_value('')
                    with page.expect_file_chooser() as dialog: picker.click()
                    dialog.value.set_files(selected)
                    expect(submit).to_be_enabled(); submit.click(); expect(page.locator('#consent')).to_be_focused(); assert not uploads
                    page.unroute(status_url)
                    page.get_by_role('button',name='Recheck availability' if args.ui=='react' else 'Check readiness again').click()
                    expect(page.locator('#readiness')).to_contain_text('Validated frozen model ready',timeout=15000)
                    assert picker.evaluate('(el) => el.files[0]?.name') == filename
                    expect(submit).to_be_enabled(); submit.click(); expect(page.locator('#consent')).to_be_focused(); assert not uploads
                    checks.append('real file chooser and local validation work during a 502; retry keeps the image without uploading it')
                    page.locator('#consent').check()
                    with page.expect_response(lambda r: r.url.endswith('/api/v1/analyze') and r.request.method=='POST') as posted: submit.click()
                    assert posted.value.status == 201
                    expect(page.locator('#message')).to_have_text('Report saved.',timeout=20000);expect(page.locator('#decision')).to_have_text('Possible fracture flagged');assert uploads == [(mime,'deidentified',pixels)];expect(page.locator('#source')).to_have_text('template');expect(page.locator('#disclaimer')).to_have_text(llm_report.DISCLAIMER);checks.append('browser submitted exact selected bytes once → actual preprocessing/Torch policy with test weights → saved report')
                    preview = page.locator('#region-preview'); expect(preview).to_be_visible()
                    assert preview.evaluate('c => [c.width, c.height, ...c.getContext("2d").getImageData(25, 19, 1, 1).data]') == [96,96,245,158,11,255]
                    expect(page.locator('#region-status')).to_contain_text('not verified fracture locations')
                    checks.append('actual heatmap box from the synthetic adapter is outlined at its native image coordinates in the saved report')
                    if args.ui=='react':
                        with page.expect_download() as text_dl: page.get_by_role('button',name='Download saved report').click()
                        saved_text=Path(text_dl.value.path()).read_text();assert 'synthetic-v1' in saved_text and llm_report.DISCLAIMER in saved_text
                        with page.expect_download() as image_dl: page.get_by_role('button',name='Download image with estimated boxes').click()
                        with Image.open(image_dl.value.path()) as illustration:
                            # The original 96×96 raster is centered below its research/provenance banner.
                            assert illustration.format=='PNG' and illustration.width >= 96 and illustration.height > 96
                            left, top = (illustration.width-96)//2, illustration.height-96
                            assert illustration.convert('RGB').getpixel((left+25,top+19)) == (245,158,11)
                        checks.append('downloaded saved text matches model and disclaimer; PNG has overlay on the synthetic original')
                engine.dispose()
                # Fresh API lifespan + new DB connection, now without the injected model. The report must survive.
                with site() as address:
                    fixture_origin = address.removesuffix('/ui/')
                    target=address.removesuffix('/ui/')+'/clinical' if args.ui=='react' else address
                    page.goto(target)
                    if args.ui=='react': expect(page.locator('meta[name=veyra-api-contract]')).to_have_count(1)
                    expect(page.locator('#readiness')).to_contain_text('Frozen model bundle missing',timeout=15000)
                    expect(picker).to_be_enabled(); picker.set_input_files(selected); expect(submit).to_be_enabled()
                    page.locator('#consent').check(); submit.click(); expect(page.locator('#message')).to_contain_text('Nothing was uploaded or saved',ignore_case=True); assert len(uploads)==1
                    page.locator('#history button').click();expect(page.locator('#source')).to_have_text('template');expect(page.locator('#message')).to_have_text('Opened saved report.');expect(page.locator('#reference')).to_contain_text('Report');checks.append('restart/reconnect, missing real weights allows selection but refuses new prediction, saved report reopens')
                    expect(page.locator('#region-preview')).to_be_hidden()
                    expect(page.locator('#region-status')).to_contain_text('original image is not available')
                    if args.ui=='react':
                        expect(page.get_by_role('button',name='Download image with estimated boxes')).to_have_count(0)
                        base=address.removesuffix('/ui/')
                        page.goto(base+'/academy');expect(page.get_by_text('No published cases yet.')).to_be_visible()
                        page.get_by_role('button',name='References').click();expect(page.get_by_text('No references registered yet.')).to_be_visible()
                        page.goto(base+'/signin');expect(page.get_by_role('status')).to_contain_text('Private local development session')
                        page.goto(base+'/patient');expect(page.get_by_role('heading',name='Understanding an X-ray report')).to_be_visible();expect(page.locator('input[type=file]')).to_have_count(0)
                        checks.append('React Academy catalog/references and verified session use the API; no patient upload form')
                    assert len(uploads)==1  # history, route navigation and readback never submit another prediction
                assert external.call_count==0 and not blocked and not errors;checks.append('no provider calls, no external browser requests, no JavaScript errors');ctx.close();browser.close()
            with Session(engine) as db:
                row=db.scalars(select(AIAnalysis)).one();image=db.scalars(select(Xray)).one();assert row.xray_id==image.id and (root/'objects'/image.storage_bucket/image.object_key).read_bytes()==pixels and 'fixture-never-persist-name' not in image.object_key
                assert inspect(engine).has_table('alembic_version') and 'ix_ai_analyses_recent_model' in {ix['name'] for ix in inspect(engine).get_indexes('ai_analyses')};checks.append('verified linked xrays + ai_analyses rows and private image bytes independently')
            engine.dispose()
        result={'ui':args.ui, 'image_format':args.image_format, 'database':'PostgreSQL' if args.pg_bin else 'SQLite','scope':'isolated synthetic browser smoke; no release model or clinical evidence','checks':checks,'passed':len(checks)}
        if args.receipt:args.receipt.parent.mkdir(parents=True,exist_ok=True);args.receipt.write_text(json.dumps(result,indent=2)+'\n')
        print(f"{len(checks)} browser integration checks passed ({result['database']}); no live AI calls.")

if __name__=='__main__':main()
