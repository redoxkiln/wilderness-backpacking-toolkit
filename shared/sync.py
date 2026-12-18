"""Copy shared/save-to-file.js into the pages that use it, so each page stays a single file.

Run from anywhere: python shared/sync.py
The food planner also picks it up when you run its build.py.
"""
import pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
code = (ROOT / 'shared' / 'save-to-file.js').read_text(encoding='utf-8')
BEGIN, END = '/* BEGIN shared/save-to-file.js */', '/* END shared/save-to-file.js */'

page = ROOT / 'gear-planner' / 'gear-planner.html'
text = page.read_text(encoding='utf-8')
pat = re.compile(re.escape(BEGIN) + r'.*?' + re.escape(END), re.S)
if not pat.search(text):
    sys.exit(page.name + ': markers not found')
page.write_text(pat.sub(lambda m: BEGIN + '\n' + code + END, text), encoding='utf-8')
print('updated', page.relative_to(ROOT))

fp = ROOT / 'food-planner'
subprocess.run([sys.executable, str(fp / 'build.py'), str(fp / 'src'), str(fp / 'food-planner.html')], check=True)
