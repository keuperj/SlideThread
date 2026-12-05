"""Test the icon palette and linking existing Python files in a fresh deck."""
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from template_smoke import REPO, serve


def check(page, root):
    runs = []
    page.on('request', lambda req: runs.append(req) if req.url.endswith('/api/run') else None)
    palette = page.locator('#objectPalette')
    existing = palette.get_by_role('button', name='Add Python from file')
    expect(palette.get_by_role('button')).to_have_count(14)
    palette.get_by_role('button', name='Add ellipse').click()
    expect(page.locator('#objects option:checked')).to_contain_text('ellipse')
    page.get_by_role('button', name='Remove object').click()
    existing.click()
    expect(page.locator('#codeMessage')).to_contain_text('No Python files')
    expect(page.locator('#linkCode')).to_be_disabled()
    page.keyboard.press('Escape')
    folder = root/'code'/'charts'; folder.mkdir()
    file = folder/'signal.py'; file.write_text('print(42)')
    (folder/'notes.txt').write_text('not a cell')
    (root/'code'/'outside.py').symlink_to(Path(__file__).resolve())
    existing.click()
    expect(page.locator('#codeFiles option')).to_have_count(1)
    page.select_option('#codeFiles', 'code/charts/signal.py'); page.click('#linkCode')
    cell = page.locator('#layout .code-pane textarea')
    expect(cell).to_have_value('print(42)')
    cell.fill('print(43)'); page.click('#save'); expect(page.locator('#status')).to_have_text('Saved')
    assert file.read_text()=='print(43)'
    assert json.loads((root/'deck.json').read_text())['slides'][0]['elements'][-1]['src']=='code/charts/signal.py'
    page.reload(); expect(cell).to_have_value('print(43)')
    palette.get_by_role('button',name='New Python cell').click(); expect(cell.last).to_have_value('')
    page.click('#editTemplate'); expect(existing).to_be_hidden()
    expect(palette.get_by_role('button',name='Add slide counter')).to_be_visible()
    assert page.locator('#inspector button:visible').evaluate_all("bs => bs.every(b => b.title && b.getAttribute('aria-label') && b.querySelector('svg') && !b.textContent.trim())")
    assert not runs


def check_canvas_shortcuts(page):
    popup = page.locator('#canvasPalette')
    selected = page.locator('#layout .selected')

    def middle_click():
        rect = page.locator('#layout').bounding_box()
        x, y = round(rect['x'] + rect['width']*.38), round(rect['y'] + rect['height']*.28)
        page.mouse.click(x,y,button='middle')
        return [(v - rect[k])*960/rect['width'] for v,k in [(x,'x'),(y,'y')]]

    def verify_position(expected):
        pos = selected.evaluate('el => [parseFloat(el.style.left), parseFloat(el.style.top)]')
        assert all(abs(a-b)<=1 for a,b in zip(pos,expected)), (pos,expected)

    # check() leaves us in the template editor. Use a portrait viewport for the slide.
    page.select_option('#resolution','768x1024')
    point = middle_click()
    expect(popup.get_by_role('button',name='New Python cell')).to_have_count(0)
    popup.get_by_role('button',name='Add slide counter').click();verify_position(point)
    page.keyboard.press('Delete');expect(selected).to_have_count(0)
    page.click('#editTemplate')
    point = middle_click();popup.get_by_role('button',name='Add text',exact=True).click();verify_position(point)
    ident = selected.get_attribute('data-id');obj=page.locator(f'[data-id="{ident}"]')
    obj.dblclick();editor=obj.locator('textarea');editor.fill('hello');editor.press('Home');editor.press('Delete')
    expect(editor).to_have_value('ello');editor.press('Shift+Enter')
    middle_click();page.keyboard.press('Escape');expect(popup).to_be_hidden()
    page.click('#present');middle_click();expect(popup).to_be_hidden()
    page.keyboard.press('Delete');expect(obj).to_have_count(1);page.keyboard.press('Escape')
    obj.click();page.keyboard.press('Delete');expect(obj).to_have_count(0)
    point=middle_click();popup.get_by_role('button',name='Add Python from file').click()
    page.click('#linkCode');verify_position(point)
    code=selected.locator('textarea');code.focus();code.press('Home');code.press('Delete');expect(code).to_have_value('rint(43)')
    page.locator('#objects').focus();page.keyboard.press('Delete');expect(selected).to_have_count(0)


def check_graphics(page):
    palette=page.locator('#objectPalette'); props=page.locator('#properties'); view=page.locator('#layout .selected .object-view')
    palette.get_by_role('button',name='Add line',exact=True).click()
    props.get_by_label('Direction').select_option('up');props.get_by_label('Line style').select_option('dashed')
    props.get_by_label('Arrowheads').select_option('both');props.get_by_label('Line width').fill('6')
    props.get_by_label('Line color').fill('#cc6600');props.get_by_label('Drop shadow').check()
    props.get_by_label('Blur radius').fill('5');props.get_by_label('Transparency').fill('100')
    expect(view).to_have_css('opacity','0');expect(page.locator('#layout .selected .resize')).to_be_visible()
    props.get_by_label('Transparency').fill('40');expect(view.locator('polygon')).to_have_count(2)
    expect(view.locator('line')).to_have_attribute('stroke-dasharray','24 12');expect(view).to_have_css('opacity','0.6')
    expect(page.locator('#slides line[stroke="#cc6600"]')).to_have_count(1)
    for kind in ('rectangle','ellipse','arrow'):
        palette.get_by_role('button',name='Add '+kind,exact=True).click();props.get_by_label('Border width').fill('4')
        props.get_by_label('Border style').select_option('dotted');props.get_by_label('Border color').fill('#113355')
        expect(view.locator('[stroke="#113355"]')).to_have_attribute('stroke-dasharray','0 8')
        radius=props.get_by_label('Corner radius',exact=True)
        if kind=='rectangle':
            rect=view.locator('rect');expect(radius).to_have_value('0');expect(rect).to_have_attribute('rx','0')
            radius.fill('8192');limit=min(float(rect.get_attribute(k)) for k in ('width','height'))/2
            assert float(rect.get_attribute('rx'))==float(rect.get_attribute('ry'))==limit
            radius.fill('12.5');expect(page.locator('#slides rect[rx="12.5"]')).to_have_count(1)
        else:expect(radius).to_have_count(0)
    page.click('#save');expect(page.locator('#status')).to_have_text('Saved');page.click('#reload');expect(page.locator('#status')).to_have_text('Loaded from disk')
    page.click('#present');expect(page.locator('body.present #layout line')).to_have_attribute('stroke-width','6')
    expect(page.locator('body.present #layout rect[rx="12.5"]')).to_have_attribute('ry','12.5')
    page.keyboard.press('Escape');expect(page.locator('#initSplash')).to_be_hidden()
    # Both exporters must serialize the artwork and effects, not editing handles.
    for pdf in (False,True):
        assert page.evaluate('''async pdf=>new DOMParser().parseFromString(await exportDocument(pdf),'text/html').querySelector('.item rect[rx="12.5"][ry="12.5"]')!==null''',pdf)
        assert page.evaluate('''async pdf=>{const d=new DOMParser().parseFromString(await exportDocument(pdf),'text/html'),line=d.querySelector('.item line');return line.getAttribute('stroke')==='#cc6600' && line.closest('.item').style.opacity==='0.6' && line.closest('.item').style.filter.includes('5px') && d.querySelectorAll('.item [stroke="#113355"]').length===3;}''',pdf)


def check_arrangement(page):
    palette=page.locator('#objectPalette');props=page.locator('#properties');box=page.locator('#layout .selected')
    palette.get_by_role('button',name='Add line',exact=True).click()
    def points():
        return box.evaluate("b=>{const l=b.querySelector('line');return [1,2].map(n=>[parseFloat(b.style.left)+Number(l.getAttribute('x'+n)),parseFloat(b.style.top)+Number(l.getAttribute('y'+n))]);}")
    for i,name in enumerate(('Move line start','Move line end')):
        before=points();handle=box.get_by_role('button',name=name);handle.scroll_into_view_if_needed();h=handle.bounding_box();x=h['x']+h['width']/2;y=h['y']+h['height']/2
        assert handle.evaluate("(b,p)=>document.elementFromPoint(...p)===b",[x,y]),(h,page.evaluate("p=>document.elementFromPoint(...p)?.outerHTML",[x,y]));page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+18,y+28,steps=4);page.mouse.up();after=points()
        assert all(abs(a-b)<0.001 for a,b in zip(before[1-i],after[1-i])) and after[i]!=before[i],(i,before,after,box.evaluate("b=>b.outerHTML"))
    expect(props.get_by_label('Direction')).to_have_value('custom')
    for label in ('Add left brace','Add right brace'):
        palette.get_by_role('button',name=label).click();props.get_by_label('Rotation (degrees)').fill('75');props.get_by_label('w',exact=True).fill('62')
        assert 'rotate(75deg)' in box.get_attribute('style')
    palette.get_by_role('button',name='Add emoji').click();page.locator('#emojiPicker').get_by_role('button',name='Rocket').click()
    expect(box.locator('svg text')).to_have_text('🚀');ident=box.get_attribute('data-id')
    order=lambda:page.locator('#layout .obj:not(.template-object)').evaluate_all('bs=>bs.map(b=>b.dataset.id)')
    original=order();n=len(original)
    for label,idx in [('Send to back',0),('Move one layer forward',1),('Bring to front',n-1),('Move one layer backward',n-2)]:
        props.get_by_role('button',name=label).click();assert order().index(ident)==idx
    last=order();page.click('#save');expect(page.locator('#status')).to_have_text('Saved');page.click('#reload');expect(page.locator('#status')).to_have_text('Loaded from disk');assert order()==last
    assert page.evaluate('elements().some(e=>e.endpoints?.length===2)');expect(page.locator('#slides svg text').filter(has_text='🚀')).to_have_count(1)
    for pdf in (False,True):
        assert page.evaluate('''async pdf=>{const d=new DOMParser().parseFromString(await exportDocument(pdf),'text/html'),items=[...d.querySelectorAll('.item')];return items.at(-2).textContent==='🚀'&&items.filter(el=>el.style.transform==='rotate(75deg)').length===2;}''',pdf)


def check_object_keys(page,root):
    page.get_by_role('button',name='Add text',exact=True).click()
    props=page.locator('#properties');box=page.locator('#layout .selected');obj=page.locator('#objects')
    props.get_by_label('Font family').select_option('Liberation Serif');original=obj.input_value()
    assert page.evaluate('''async()=> (await document.fonts.load('30px "Liberation Serif"')).length===1''')
    props.get_by_label('content',exact=True).fill('');props.get_by_label('content',exact=True).press_sequentially('dbf+-')
    assert obj.input_value()==original
    props.get_by_role('button',name='Duplicate object').click();copy=obj.input_value();assert copy!=original
    expect(box.locator('.object-view')).to_have_text('dbf+-');expect(props.get_by_label('Font family')).to_have_value('Liberation Serif')
    box.focus();page.keyboard.press('d');temp=obj.input_value();assert temp not in (copy,original)
    order=lambda:page.locator('#layout .obj:not(.template-object)').evaluate_all('els=>els.map(e=>e.dataset.id)')
    assert order()[-3:]==[original,copy,temp];page.keyboard.press('b');assert order()[-3:]==[original,temp,copy]
    page.keyboard.press('f');assert order()[-3:]==[original,copy,temp]
    page.keyboard.press('+');expect(props.get_by_label('size',exact=True)).to_have_value('31');page.keyboard.press('-');expect(props.get_by_label('size',exact=True)).to_have_value('30')
    page.keyboard.press('Delete');assert temp not in order();page.click('#save');expect(page.locator('#status')).to_have_text('Saved')
    page.click('#reload');expect(page.locator('#status')).to_have_text('Loaded from disk');obj.select_option(copy);expect(props.get_by_label('Font family')).to_have_value('Liberation Serif')
    html=root/'test-export.html';html.write_text(page.evaluate('exportDocument(false)'))
    offline=page.context.browser.new_context(offline=True)
    try:
        site=offline.new_page();site.goto(html.as_uri());font=site.get_by_text('dbf+-',exact=True).first
        assert 'Liberation Serif' in font.evaluate('el=>getComputedStyle(el).fontFamily')
        assert site.evaluate('''async()=> (await document.fonts.load('30px "Liberation Serif"')).length===1''')
    finally:offline.close()


if __name__=='__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        root=Path(tmp)/'deck'
        subprocess.run([sys.executable,'-m','slidethreads','init',str(root)],check=True,cwd=REPO)
        with serve(root) as url:
            browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
            page=browser.new_page(viewport={'width':1400,'height':900});page.set_default_timeout(5000)
            page.goto(url); check(page,root); check_canvas_shortcuts(page); check_graphics(page); check_arrangement(page); check_object_keys(page,root); browser.close()
        print('Inspector browser smoke test passed')