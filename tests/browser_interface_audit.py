"""Chromium UI/a11y audit against a disposable migrated database. No real records or network calls."""
import argparse
import json
import os
import re
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlsplit

from browser_workspace_smoke import ROOT, run, site


def seed():
    from sqlalchemy.orm import Session
    from app.database import engine
    from app.models.case_study import AICaseStudy
    from app.models.enums import PublicationStatus, ReviewStatus
    from app.models.paper import ResearchPaper
    def case(title, published):
        return AICaseStudy(title=title, anatomical_region='Wrist', suspected_fracture_type='fixture',
                           ai_case_description='Draft fixture text', ai_anatomical_explanation='fixture',
                           ai_treatment_education='fixture', ai_rehabilitation_info='fixture',
                           publication_status=PublicationStatus.PUBLISHED if published else PublicationStatus.DRAFT,
                           review_status=ReviewStatus.APPROVED, is_expert_reviewed=True,
                           reviewed_case_description='Approved teaching summary for the interface test.')
    with Session(engine) as db:
        db.add_all([case('Atlas fixture · wrist', True), case('Hidden draft fixture', False)])
        for i in range(12):
            db.add(ResearchPaper(title=f'Fixture reference {i:02}', authors=['Educational fixture'],
                                 publication_year=2026, journal='Offline fixture catalog',
                                 doi='10.1234/example-only' if i == 11 else None))
        db.commit()


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--chrome', required=True); parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(); out = args.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import expect, sync_playwright
    axe = ROOT/'frontend/node_modules/axe-core/axe.min.js'
    if not axe.exists(): raise RuntimeError('Run npm ci in frontend first')
    checks, scans, layouts, faults, offsite, csp = [], [], [], [], [], []
    with tempfile.TemporaryDirectory(prefix='veyra-ui-') as tmp:
        root=Path(tmp)
        os.environ.update(DATABASE_URL='sqlite:///'+str(root/'db'), LOCAL_STORAGE_DIR=str(root/'objects'),
                          STORAGE_PROVIDER='local', APP_ENV='development', VEYRA_AUTH_MODE='local',
                          VEYRA_FROZEN_BUNDLE=str(root/'absent'), VEYRA_LIVE_EXPLANATIONS='0',
                          PYTHON_DOTENV_DISABLED='1', HF_HUB_OFFLINE='1', API_V1_PREFIX='/api/v1')
        run([sys.executable,'-m','alembic','upgrade','head']); seed()
        with site() as addr, sync_playwright() as pw:
            base=addr.removesuffix('/ui/')
            browser=pw.chromium.launch(executable_path=args.chrome,headless=True)
            def context(width=1440,height=960,**opts):
                ctx=browser.new_context(viewport={'width':width,'height':height},**opts)
                def guard(route):
                    if route.request.url.startswith(base+'/'):route.continue_()
                    else:offsite.append(urlsplit(route.request.url).scheme);route.abort()
                ctx.route('**/*',guard); ctx.add_init_script(path=str(axe))
                # axe may inject its own temporary styles; report only the application's CSP events.
                ctx.expose_binding('recordCsp', lambda _, directive: csp.append(directive))
                ctx.add_init_script("document.addEventListener('securitypolicyviolation', e=>{if(!window.__axeActive)window.recordCsp(e.effectiveDirective)})")
                p=ctx.new_page();p.set_default_timeout(6500);p.on('pageerror',lambda e:faults.append(str(e)[:180]));return ctx,p
            def visit(p,path):
                response=p.goto(base+path);expect(p.get_by_role('heading',level=1)).to_be_visible();return response
            def width_ok(p,label):
                geom=p.evaluate('''() => ({w:innerWidth,page:document.documentElement.scrollWidth,h1:document.querySelector('h1').getBoundingClientRect().width})''')
                assert geom['page'] <= geom['w']+1 and geom['h1'] > 0, (label,geom)
                layouts.append({'view':label,'width':geom['w']})
            def audit(p,label):
                result=p.evaluate('''async () => {window.__axeActive=true;try{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});return r.violations.map(v=>({id:v.id,impact:v.impact,targets:v.nodes.map(n=>n.target.join(' '))}))}finally{setTimeout(()=>window.__axeActive=false,0)}}''')
                scans.append({'view':label,'violations':result});(out/'axe-progress.json').write_text(json.dumps(scans,indent=2))
            ctx,p=context();visit(p,'/');main=p.locator('#main-content');expect(main).to_have_attribute('data-motion-ready','on');expect(p.locator('html')).to_have_class(re.compile(r'\blenis\b'))
            assert not p.evaluate("performance.getEntriesByType('resource').some(r=>r.name.includes('edge-'))");edge=p.get_by_role('button',name='Edge view');edge.click();expect(p.get_by_alt_text('Wrist edge rendering of teaching illustration')).to_be_visible();p.evaluate("document.querySelector('.film-image').decode()");expect(edge).to_have_attribute('aria-pressed','true');p.screenshot(path=str(out/'edge-desktop.png'));edge.click();p.get_by_role('button',name='Elbow').click();expect(p.get_by_alt_text('Elbow teaching illustration')).to_be_visible();p.get_by_role('button',name='Wrist').click()
            p.evaluate("document.querySelector('.film-image').decode()");p.wait_for_timeout(1250);p.screenshot(path=str(out/'overview-desktop.png'))
            audit(p,'desktop overview');width_ok(p,'overview');p.mouse.wheel(0,520);assert p.evaluate('''() => new Promise(resolve=>{const deadline=performance.now()+4000;const f=()=>{if(scrollY>200||performance.now()>deadline)resolve(scrollY);else requestAnimationFrame(f)};f()})''')>200;p.get_by_role('button',name=re.compile(r'^Motion (on|off)$')).click();expect(p.locator('html')).not_to_have_class(re.compile(r'\blenis\b'))
            p.reload();expect(p.get_by_role('button',name=re.compile(r'^Motion (on|off)$'))).to_have_attribute('aria-pressed','false');p.get_by_role('button',name=re.compile(r'^Motion (on|off)$')).click();expect(main).to_have_attribute('data-motion-ready','on');p.emulate_media(reduced_motion='reduce');expect(p.locator('html')).not_to_have_class(re.compile(r'\blenis\b'));p.emulate_media(reduced_motion='no-preference');expect(main).to_have_attribute('data-motion-ready','on')
            p.get_by_role('link',name='Open workspace',exact=True).click();expect(p.locator('#readiness')).to_contain_text('Frozen model bundle missing');expect(p.locator('html')).not_to_have_class(re.compile(r'\blenis\b'));expect(main).to_be_focused(); expect(p.locator('#image')).to_be_enabled();expect(p.locator('#submit')).to_be_enabled();assert not p.locator('#image').evaluate('el => el.validity.valid');p.get_by_role('button',name='Recheck availability').click();expect(p.locator('#readiness')).to_contain_text('Frozen model bundle missing')
            p.screenshot(path=str(out/'workspace-desktop.png'));audit(p,'desktop research / release missing');width_ok(p,'research');checks.append('desktop GSAP/Lenis lifecycle, real scroll, plate change, persisted motion preference, route focus, actual missing-release gate')
            p.get_by_role('navigation',name='Primary').get_by_role('link',name='Academy').click();expect(p.get_by_text('Atlas fixture · wrist')).to_be_visible();expect(p.get_by_text('Hidden draft fixture')).to_have_count(0);p.get_by_text('Atlas fixture · wrist').click();expect(p.get_by_text('Approved teaching summary for the interface test.')).to_be_visible();p.get_by_role('button',name='Shoulder').click();expect(p.get_by_alt_text('Shoulder teaching illustration')).to_be_visible();audit(p,'desktop academy / published SQL case and teaching plate');width_ok(p,'academy')
            p.get_by_role('button',name='References',exact=True).click();expect(p.get_by_role('heading',name='Fixture reference 11')).to_be_visible();expect(p.get_by_role('link',name='Open publication')).to_have_attribute('href','https://doi.org/10.1234/example-only');p.get_by_role('button',name='Next',exact=True).click();expect(p.get_by_text('Page 2 of 2')).to_be_visible();expect(p.get_by_role('heading',name='Fixture reference 00')).to_be_visible();p.get_by_role('button',name='Previous').click();expect(p.get_by_text('Page 1 of 2')).to_be_visible();audit(p,'desktop references / populated and paginated')
            p.get_by_role('button',name='Condition library').click();search=p.get_by_role('searchbox');search.fill('does-not-exist');expect(p.get_by_text('No matching conditions.')).to_be_visible();p.get_by_role('button',name='Clear search').click();search.fill('wrist');expect(p.get_by_text('1 entry',exact=True)).to_be_visible();p.locator('.disclosure summary').click();expect(p.get_by_text('A break near the wrist end',exact=False)).to_be_visible();audit(p,'desktop condition search')
            p.get_by_role('button',name='Knowledge quiz').click();expect(p.get_by_role('button',name='Check answer')).to_be_disabled()
            for i in range(3):
                p.get_by_role('radio').nth(i).check();p.get_by_role('button',name='Check answer').click();expect(p.get_by_text('Correct.',exact=True)).to_be_visible();p.get_by_role('button',name='See result' if i==2 else 'Next question').click()
            expect(p.get_by_text('You answered 3 of 3 questions correctly.')).to_be_visible();p.get_by_role('button',name='Try again').click();audit(p,'desktop quiz');checks.append('real published-only cases, six illustrative plates, paper pages + source link, condition search/no-result/reset and scored three-question quiz')
            p.route('**/api/v1/academy/references*',lambda route:route.fulfill(status=503,content_type='application/json',body='{"detail":"Catalog temporarily unavailable."}'));p.get_by_role('button',name='References').click();expect(p.get_by_role('alert')).to_contain_text('temporarily unavailable');p.unroute('**/api/v1/academy/references*');p.get_by_role('button',name='Retry catalog').click();expect(p.get_by_role('heading',name='Fixture reference 11')).to_be_visible()
            p.route('**/api/v1/session',lambda route:route.fulfill(status=401,content_type='application/json',body='{}'));visit(p,'/signin');expect(p.get_by_role('status')).to_contain_text('not authorized');expect(p.locator('input[type=password]')).to_have_count(0);p.unroute('**/api/v1/session');p.get_by_role('button',name='Recheck session').click();expect(p.get_by_role('status')).to_contain_text('Private local development session');audit(p,'desktop access');width_ok(p,'access')
            visit(p,'/patient');p.get_by_text('What is a “view”?').click();expect(p.get_by_text('A view is an image',exact=False)).to_be_visible();expect(p.locator('input[type=file]')).to_have_count(0);audit(p,'desktop patient');width_ok(p,'patient')
            p.get_by_role('navigation',name='Project information').get_by_role('link',name='Data handling').click();expect(p.locator('#data-handling')).to_be_focused();audit(p,'desktop project notes');width_ok(p,'notes');assert visit(p,'/no-such/page').status==404;expect(p.get_by_role('heading',name='This page isn’t here.')).to_be_visible();audit(p,'desktop 404');visit(p,'/ui/');expect(p.locator('#image')).to_be_enabled();expect(p.locator('#submit')).to_be_enabled();assert not p.locator('#image').evaluate('el => el.validity.valid');audit(p,'desktop lightweight workspace');checks.append('catalog 503/session 401 recovery, real session retry, patient disclosure, footer hash + focus, true 404 and lightweight fallback')
            ctx.close()
            for width in (320,390,768,1024):
                compact=width<900;ctx,p=context(width,844,is_mobile=compact,has_touch=compact,reduced_motion='no-preference' if compact else 'reduce');visit(p,'/');width_ok(p,'overview');assert not p.evaluate("document.documentElement.classList.contains('lenis')");assert not p.evaluate("performance.getEntriesByType('resource').some(r=>r.name.includes('instrumentMotion'))")
                if width==390:
                    p.evaluate("document.querySelector('.film-image').decode()");p.screenshot(path=str(out/'overview-mobile.png'));audit(p,'mobile overview')
                    menu=p.get_by_role('button',name='Open navigation');menu.focus();p.keyboard.press('Enter');expect(menu.or_(p.get_by_role('button',name='Close navigation'))).to_have_attribute('aria-expanded','true');audit(p,'mobile expanded navigation');p.keyboard.press('Escape');expect(menu).to_be_focused();menu.click();p.get_by_role('navigation',name='Primary').get_by_role('link',name='Research workspace').click();expect(p.locator('#readiness')).to_contain_text('Frozen model bundle missing');expect(p.get_by_role('button',name='Open navigation')).to_have_attribute('aria-expanded','false');p.screenshot(path=str(out/'workspace-mobile.png'));audit(p,'mobile research')
                for path in ['/clinical','/academy','/academy?view=research','/academy?view=library','/academy?view=quiz','/patient','/signin','/about','/ui/']:
                    visit(p,path);width_ok(p,path)
                    if width==390:
                        if path=='/academy':p.screenshot(path=str(out/'academy-mobile.png'))
                        if path!='/clinical': audit(p,'mobile '+path)
                ctx.close()
            ctx,p=context(reduced_motion='reduce');visit(p,'/');p.keyboard.press('Tab');expect(p.get_by_role('link',name='Skip to content')).to_be_focused();p.keyboard.press('Enter');expect(p.locator('main')).to_be_focused();expect(p.get_by_role('button',name=re.compile(r'^Motion (on|off)$'))).to_be_disabled();assert not p.evaluate("performance.getEntriesByType('resource').some(r=>r.name.includes('instrumentMotion'))");ctx.close();browser.close();checks.append('320/390/768/1024 widths, native touch and reduced motion, no animation chunk, keyboard skip link and mobile menu Escape/focus')
    violations=sum(len(s['violations']) for s in scans)
    receipt=dict(scope='isolated Chromium, synthetic catalog rows, no release model or external calls; automated WCAG A/AA checks are not certification',checks=checks,layouts=layouts,axe=scans,violations=violations,js_errors=faults,external_requests=offsite,app_csp_violations=csp)
    (out/'browser-ux.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(f'{len(layouts)} layout checks; {len(scans)} axe scans; {violations} violations; {len(faults)} JS errors; {len(offsite)} external requests; {len(csp)} app CSP violations')
    if violations or faults or offsite or csp:raise AssertionError('See browser-ux.json for failing checks')


if __name__=='__main__': main()
