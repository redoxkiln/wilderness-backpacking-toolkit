import sys, pathlib
src = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2])
t = (src/'template.html').read_text(encoding='utf-8')
shared = (pathlib.Path(__file__).resolve().parent.parent/'shared'/'save-to-file.js').read_text(encoding='utf-8')
t = t.replace('/*SHARED*/', shared).replace('/*ENGINE*/', (src/'engine.js').read_text(encoding='utf-8')).replace('/*UI*/', (src/'ui.js').read_text(encoding='utf-8'))
out.write_text(t, encoding='utf-8')
print(out, len(t))
