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
    expect(palette.get_by_role('button')).to_have_count(10)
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


if __name__=='__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        root=Path(tmp)/'deck'
        subprocess.run([sys.executable,'-m','slidethreads','init',str(root)],check=True,cwd=REPO)
        with serve(root) as url:
            browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
            page=browser.new_page(viewport={'width':1400,'height':900});page.set_default_timeout(5000)
            page.goto(url); check(page,root); check_canvas_shortcuts(page); browser.close()
        print('Inspector browser smoke test passed')