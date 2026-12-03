import pathlib, os
os.chdir(r'C:\Users\furka\Desktop\english-game\local-ai')

p1 = pathlib.Path('learning/errors_p1.txt').read_text(encoding='utf-8')
p2 = pathlib.Path('learning/errors_p2.txt').read_text(encoding='utf-8')
final = p1 + '\n' + p2
pathlib.Path('learning/errors.py').write_text(final, encoding='utf-8')
print('MERGED:', pathlib.Path('learning/errors.py').stat().st_size, 'bytes')
import subprocess, sys
r = subprocess.run([sys.executable, '-m', 'py_compile', 'learning/errors.py'], capture_output=True)
if r.returncode == 0:
    print('SYNTAX_OK')
else:
    print('SYNTAX_ERROR:', r.stderr.decode()[:300])