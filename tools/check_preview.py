"""Drive the generated offline page in a new browser context. No server, profile or network."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


def require(ok, label):
    if not ok:
        raise ValueError(label)


def test(folder, browser, where):
    where.mkdir(parents=True, exist_ok=False)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=browser)
        try:
            page = br.new_page(offline=True, viewport={'width':1440,'height':960})
            errors = []
            page.on('pageerror',lambda exc: errors.append(str(exc)))
            page.on('request',lambda req: errors.append(req.url) if req.url.startswith(('https:', 'http:')) else None)
            page.goto((folder.resolve()/'index.html').as_uri())
            page.wait_for_function('window.workbench || window.failure')
            require(not page.evaluate('window.failure'), page.evaluate('window.failure'))
            page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))')
            page.screenshot(path=where/'start.png', full_page=True)
            before = page.locator('canvas').first.screenshot()
            visible = page.evaluate("""()=>Array.from(document.querySelectorAll('canvas'), c=>{
                const copy=document.createElement('canvas');copy.width=copy.height=32;
                const ctx=copy.getContext('2d'); ctx.drawImage(c,0,0,32,32);
                return ctx.getImageData(0,0,32,32).data.filter((x,i)=>i%4===3&&x>100).length;
            })""")
            require(all(v>32 for v in visible), f'empty canvas: {visible}')
            page.locator('#physics').uncheck()
            page.locator('#body').uncheck()
            page.locator('#grid button[title="36° / 18°"]').click()
            page.wait_for_function("""workbench.stages.every(s=>{
                const k=s.profile?.pitchKeys || [0,15,30];
                return Math.abs(s.actual().ParamAngleY-(k[1]+(k[2]-k[1])/9))<.001;
            })""")
            page.locator('#limit').uncheck()
            page.wait_for_function('workbench.stages.every(s=>s.actual().ParamAngleX===30&&s.actual().ParamAngleY===30)')
            page.locator('[data-mode="bare"]').click()
            page.wait_for_function('workbench.mode()==="bare"')
            bare = page.locator('canvas').first.screenshot()
            page.locator('[data-mode="rear"]').click()
            page.wait_for_function('workbench.mode()==="rear"')
            rear = page.locator('canvas').first.screenshot()
            require(len({before,bare,rear})==3,'no visible change between modes')
            page.locator('#reset').click()
            page.select_option('#camera','mouth')
            for name in ('A','E','I','O','U'):
                page.locator('[data-vowel="'+name+'"]').click()
                page.wait_for_function('name=>workbench.stages.every(s=>Math.abs(s.actual().ParamMouthOpenY-StudioMotion.vowels[name][0])<.001)',arg=name)
            page.select_option('#mood','0')
            page.locator('#closed').check()
            page.wait_for_function('workbench.stages.every(s=>s.actual().ParamMouthOpenY===0)')
            page.locator('#physics').check()
            page.locator('#body').check()
            page.locator('#gentle').click()
            page.wait_for_function('workbench.state()==="play"&&+document.querySelector("#time").value>8')
            page.locator('#play').click()
            require(page.evaluate('document.querySelector("#scale").value==="80"&&workbench.state()==="pause"'), 'preset')
            page.locator('#reset').click()
            page.set_viewport_size({'width':390,'height':844})
            page.screenshot(path=where/'narrow.png',full_page=True)
            require(page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'horizontal overflow')
            require(not errors, errors)
            facts = page.evaluate('workbench.stages.map(s=>({moc:s.hash,params:Object.keys(s.actual()).length,physics:s.physics}))')
        finally:
            br.close()
    result = {'passed':True,'offline':True,'models':facts,'viewports':[[1440,960],[390,844]]}
    (where/'check.json').write_text(json.dumps(result,indent=2)+'\n', encoding='utf-8')
    print(result)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--browser')
    p.add_argument('--out',type=Path,required=True)
    args = p.parse_args()
    test(args.folder,args.browser,args.out)
