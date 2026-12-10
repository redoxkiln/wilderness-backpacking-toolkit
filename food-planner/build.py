import sys, pathlib
src = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2])
t = (src/'template.html').read_text()
t = t.replace('/*ENGINE*/', (src/'engine.js').read_text()).replace('/*UI*/', (src/'ui.js').read_text())
out.write_text(t)
print(out, len(t))
