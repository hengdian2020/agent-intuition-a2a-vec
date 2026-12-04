#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import hashlib, zipfile
from pathlib import Path

R = Path(__file__).resolve().parent
OUT = Path('/Users/apple/.sclaw/projects/61fcf9c3-98cd-44d7-8574-807974595ff6/workspace/deliverables')
OUT.mkdir(parents=True, exist_ok=True)
ZIP = OUT / 'RE_SKELETON_20261204_S1_T1.zip'
TOP = 'RE_SKELETON_20261204_S1_T1'
bad = ('__pycache__', '.git', '/work_print', '/work/', '/work2/', '/work3/', '/work4/', '/work5/', '/PRINT_')
files = []
for p in R.rglob('*'):
    if not p.is_file():
        continue
    rel = p.relative_to(R).as_posix()
    if any(x in rel for x in bad) or p.name in ('.DS_Store',):
        continue
    files.append(p)
files = sorted(set(files))
manifest = R / 'MANIFEST_SHA256.txt'
files = [p for p in files if p != manifest]
manifest.write_text('\n'.join(
    f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(R).as_posix()}'
    for p in files
) + '\n', encoding='utf-8')
with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
    for p in files + [manifest]:
        z.write(p, f'{TOP}/{p.relative_to(R).as_posix()}')
print('ZIP', ZIP)
print('files', len(files) + 1, 'bytes', ZIP.stat().st_size)
print('sha256', hashlib.sha256(ZIP.read_bytes()).hexdigest())
