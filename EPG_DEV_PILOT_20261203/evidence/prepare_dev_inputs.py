#!/usr/bin/env python3
"""Prepare all DEV cases x 4 arms under an independent pilot workdir.
Copies fixtures byte-for-byte and re-verifies pool_lib.input_sha256.
No ledger, no RUN.lock, no repo eval/runs changes.
"""
import shutil, sys
from pathlib import Path
REPO=Path('/Users/apple/.sclaw/workspace/agent_sop')
ROOT=Path('/Users/apple/Desktop/Agent直觉培养/EPG_DEV_PILOT_20261203')
ROUND='R-PILOT-DEV-20261203'
sys.path.insert(0,str(REPO/'eval'/'validators'))
from pool_lib import parse_pool, input_sha256
import render_prompt
entries=parse_pool(REPO/'eval'/'golden_dev.md')
arms=('A','B','C','C@retrieval_off')
for e in entries:
    src=REPO/e['fixture']
    assert input_sha256(src)==e['input_sha256'], e['case_id']
    for arm in arms:
        dst=ROOT/'runs'/ROUND/e['case_id']/arm/'input'
        dst.mkdir(parents=True,exist_ok=True)
        for name in ('summary.csv','detail.csv'):
            d=dst/name
            if d.exists(): assert d.read_bytes()==(src/name).read_bytes(), d
            else: shutil.copyfile(src/name,d)
        assert input_sha256(dst)==e['input_sha256'], (e['case_id'],arm)
(ROOT/'runs'/ROUND/'PROMPT.md').write_text(render_prompt.TEMPLATE,encoding='utf-8')
print('prepared',len(entries),'cases x',len(arms),'arms =',len(entries)*len(arms))
