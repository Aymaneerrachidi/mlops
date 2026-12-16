"""Execute the local defense notebook. Screenshots are taken from its HTML export."""
from pathlib import Path
import sys
import nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
out=root/"validation/preuves-cycle"
out.mkdir(exist_ok=True)
path=out/"Cycle-execute.ipynb"
if "--capture-only" not in sys.argv:
    nb=nbformat.read(root/"validation/Cycle.ipynb",as_version=4)
    runner=NotebookClient(nb,timeout=340,kernel_name="python3",allow_errors=True)
    runner.execute(cwd=str(root))
    nbformat.write(nb,path)
else:
    nb=nbformat.read(path,as_version=4)
errors=[(c.execution_count,o.ename) for c in nb.cells if c.cell_type=="code" for o in c.outputs if o.output_type=="error"]
if errors:
    raise RuntimeError(errors)
export=HTMLExporter(template_name="classic")
doc,_=export.from_notebook_node(nb)
html=out/"Cycle-execute.html"
html.write_text(doc,encoding="utf8")
with sync_playwright() as p:
    exe=next((Path.home()/"AppData/Local/ms-playwright").rglob("chrome-headless-shell.exe"),None)
    browser=p.chromium.launch(executable_path=str(exe) if exe else None)
    page=browser.new_page(viewport={"width":1430,"height":980},device_scale_factor=1.5)
    page.route("https://**/*",lambda route:route.abort())
    page.goto(html.as_uri(),wait_until="load")
    blocks=page.locator(".cell.code_cell")
    names=[c.metadata["proof"] for c in nb.cells if c.cell_type=="code"]
    assert blocks.count()==len(names)
    for i,name in enumerate(names):
        block=blocks.nth(i)
        assert block.locator(".output_area").count()
        block.screenshot(path=str(out/(name+".png")))
        print(name)
    browser.close()
