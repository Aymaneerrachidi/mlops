"Check language layouts and browser transport recovery with a simulated passenger."
from pathlib import Path
import runpy
from playwright.sync_api import sync_playwright

d=runpy.run_path(str(Path(__file__).with_name('demo-campus.py')))
with sync_playwright() as pw:
    binary=next((Path.home()/'AppData/Local/ms-playwright').rglob('chrome-headless-shell.exe'),None)
    b=pw.chromium.launch(executable_path=str(binary) if binary else None)
    p,h=d['enter'](b,'passenger')
    p.set_default_timeout(12000)
    p.wait_for_timeout(4500)
    for width in (320,390,1024,1440):
        p.set_viewport_size(dict(width=width,height=864))
        for lang in ('ar','darija','fr'):
            p.locator('select.language').select_option(lang)
            p.wait_for_timeout(270)
            overflow=p.evaluate('document.documentElement.scrollWidth-innerWidth')
            assert overflow==0,(width,lang,overflow)
            print(width,lang,overflow)
    p.locator('input').first.fill('Agdal')
    p.context.set_offline(True)
    p.locator('.connection').wait_for(timeout=22000)
    print('offline detected')
    p.context.set_offline(False)
    p.locator('.connection').wait_for(state='detached',timeout=14500)
    assert p.locator('input').first.input_value()=='Agdal'
    p.reload(wait_until='domcontentloaded')
    p.get_by_role('button',name='Profil',exact=True).first.wait_for()
    print('recovered, draft intact and session active after reload')
    b.close()
