#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import hashlib, os, zipfile
from pathlib import Path

R=Path(__file__).resolve().parent
OUT=Path('/Users/apple/.sclaw/projects/61fcf9c3-98cd-44d7-8574-807974595ff6/workspace/deliverables')
OUT.mkdir(parents=True,exist_ok=True)
ZIP=OUT/'RE_SKELETON_20261204_R3_2.3-2.6.zip'
TOP='RE_SKELETON_20261204_R3'

def selected():
    paths=[]
    for name in ['R3_RECEIPT.md','R3_DEF_20261204.md','R3_DEF2_20261204.md','R3_DIAG_20261204.md','R3_DIAG2_20261204.md','NODE_ENV_FIX_20261204.md',
                 'build_questions.py','build_mutations.py','build_receipt.py','package_r3.py']:
        p=R/name
        if p.exists(): paths.append(p)
    for d in ['questions','prompts','hidden','reference','harness','mutations']:
        paths += [p for p in (R/d).rglob('*') if p.is_file()]
    for d in ['Q01h','FINAL_Q01','FINAL_Q02','FINAL_Q03','FINAL_Q04','FINAL_Q05','FINAL_Q06','FINAL_Q07','FINAL_Q08','RETRY_Q07','Q07_DEF2_RECHECK','DEF2_Q07_RUN','STREAM_TEST20']:
        paths += [p for p in (R/'evidence'/'run'/d).rglob('*') if p.is_file()]
    paths += [p for p in (R/'evidence'/'PATCHES').glob('*.diff')]
    for name in ['ASSERTION_INDEX.tsv','GATE_SUMMARY.tsv','DEF2_B_RECHECK.tsv']:
        p=R/'evidence'/name
        if p.exists(): paths.append(p)
    paths += [p for p in (R/'evidence').glob('base_Q*.json')]
    paths += [p for p in (R/'evidence').glob('ref_Q*.json')]
    paths += [p for p in (R/'evidence').glob('def2_base_Q*.json')]
    paths += [p for p in (R/'evidence').glob('def2_ref_Q*.json')]
    paths += [p for p in (R/'mutations').glob('MUTATION_TABLE.json')]
    # exclude transient dirs/files
    bad=('__pycache__','.git','work_print','/work/','/work2/','/work3/','/work4/','/work5/','/PRINT_')
    out=[]
    for p in paths:
        rel=p.relative_to(R).as_posix()
        if any(x in rel for x in bad): continue
        if p.name in ('.DS_Store',): continue
        out.append(p)
    return sorted(set(out))

files=selected()
manifest=R/'MANIFEST_SHA256.txt'
lines=[]
for p in files:
    h=hashlib.sha256(p.read_bytes()).hexdigest()
    lines.append(f'{h}  {p.relative_to(R).as_posix()}')
manifest.write_text('\n'.join(lines)+'\n',encoding='utf-8')
# zip includes manifest
with zipfile.ZipFile(ZIP,'w',zipfile.ZIP_DEFLATED) as z:
    for p in files+[manifest]:
        z.write(p, f'{TOP}/{p.relative_to(R).as_posix()}')
print('ZIP',ZIP)
print('files',len(files)+1,'bytes',ZIP.stat().st_size)
print('sha256',hashlib.sha256(ZIP.read_bytes()).hexdigest())
