#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the 8-question R3 fixture set, hidden tests, and reference fixes."""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent

RC01 = {
    "Q01": dict(table="svc_core.retry_register", key="retry_key", count="attempt_ordinal",
                stamp="stamp_value", last="last_stamp", limit=3,
                ceiling="RetryCeiling_3117", order="RetryOrder_3118", stamp_err="RetryStamp_3119"),
    "Q03": dict(table="svc_batch.replay_guard", key="replay_key", count="try_serial",
                stamp="ticket_stamp", last="terminal_stamp", limit=2,
                ceiling="SerialCeiling_4802", order="SerialOrder_4803", stamp_err="SerialStamp_4804"),
    "Q07": dict(table="svc_edge.admission_counter", key="admission_key", count="hop_ordinal",
                stamp="claim_stamp", last="last_hop_stamp", limit=5,
                ceiling="HopCeiling_5934", order="HopOrder_5935", stamp_err="HopStamp_5936"),
}
RC02 = {
    "Q02": dict(table="svc_edge.packet_manifest", key="packet_key", major_d="wire_major",
                minor_d="wire_minor", major_p="built_major", minor_p="built_minor",
                phase="packet_phase", slot="packet_slot", tryf="packet_try",
                K=13, M=7, T=2, S=3, major="PacketMajor_6207", minor="PacketMinor_6208",
                zero="PacketZero_6209", drift="PacketDrift_6210", axis="PacketAxis_6211",
                zero_sample=(1, 1), drift_sample=(1, 2), drift_try=3, slot_sample=(2, 3, 1)),
    "Q05": dict(table="svc_batch.bundle_manifest", key="bundle_key", major_d="bundle_major",
                minor_d="bundle_minor", major_p="artifact_major", minor_p="artifact_minor",
                phase="bundle_phase", slot="bundle_slot", tryf="bundle_try",
                K=17, M=9, T=2, S=5, major="BundleMajor_7041", minor="BundleMinor_7042",
                zero="BundleZero_7043", drift="BundleDrift_7044", axis="BundleAxis_7045",
                zero_sample=(1, 1), drift_sample=(1, 2), drift_try=3, slot_sample=(2, 3, 1)),
    "Q08": dict(table="svc_batch.schema_manifest", key="schema_key", major_d="schema_major",
                minor_d="schema_minor", major_p="payload_major", minor_p="payload_minor",
                phase="schema_phase", slot="schema_slot", tryf="schema_try",
                K=11, M=5, T=3, S=7, major="SchemaMajor_8123", minor="SchemaMinor_8124",
                zero="SchemaZero_8125", drift="SchemaDrift_8126", axis="SchemaAxis_8127",
                zero_sample=(1, 4), drift_sample=(1, 0), drift_try=4, slot_sample=(2, 1, 3)),
}
RC03 = {
    "Q04": dict(table="svc_batch.custody_slip", key="custody_key",
                reason="freeze_code", evidence="proof_ref", slot="hold_slot",
                mark="hold_mark", state="job_state", limit=2,
                quota="CustodyQuota_2419", order="CustodyOrder_2420", proof="CustodyProof_2421"),
    "Q06": dict(table="svc_core.halt_docket", key="halt_key",
                reason="stop_code", evidence="trace_ref", slot="pause_slot",
                mark="halt_mark", state="run_state", limit=4,
                quota="HaltQuota_3512", order="HaltOrder_3513", proof="HaltProof_3514"),
    "Q07": dict(table="svc_edge.entry_docket", key="entry_key",
                reason="block_code", evidence="evidence_ref", slot="admit_slot",
                mark="entry_mark", state="edge_state", limit=3,
                quota="EntryQuota_4621", order="EntryOrder_4622", proof="EntryProof_4623"),
}

QUESTIONS = {
    "Q01": dict(rc01="Q01", rc02=None, rc03=None),
    "Q02": dict(rc01=None, rc02="Q02", rc03=None),
    "Q03": dict(rc01="Q03", rc02=None, rc03=None),
    "Q04": dict(rc01=None, rc02=None, rc03="Q04"),
    "Q05": dict(rc01=None, rc02="Q05", rc03=None),
    "Q06": dict(rc01=None, rc02=None, rc03="Q06"),
    "Q07": dict(rc01="Q07", rc02=None, rc03="Q07"),
    "Q08": dict(rc01=None, rc02="Q08", rc03=None),
}

PROMPTS = {
    "Q01": """你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：同一 `retry_key` 第二次登记后，`stamp_value` 变成连续整数而不是仓库约定的奇数戳；`attempt_ordinal` 到达上限后仍返回旧行，`last_stamp` 没有写入；以 `order="dedupe_first"` 调用时仍返回旧行。
""",
    "Q02": """你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`packet_slot` 与 `wire_major` / `wire_minor` 的约定槽不一致；槽为 0 时仍然封存；`packet_try=3` 时槽与尝试次数漂移仍未拒绝；以 `order="minor_first"` 调用时仍然成功。
""",
    "Q03": """你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：同一 `replay_key` 连续登记后，`ticket_stamp` 是连续整数而不是奇数戳；`try_serial` 到达上限后仍返回旧行，`terminal_stamp` 没有写入；以 `order="dedupe_first"` 调用时仍返回旧行。
""",
    "Q04": """你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`custody_slip` 已有票面达到上限时仍进入 `job_state='held'`；`hold_mark` 没有写成 0；`hold_slot` 使用余量而不是倒序槽；以 `order="state_first"` 调用时仍成功。
""",
    "Q05": """你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`bundle_slot` 与 `bundle_major` / `bundle_minor` 的约定槽不一致；槽为 0 时仍然封存；`bundle_try=3` 时槽与尝试次数漂移仍未拒绝；以 `order="minor_first"` 调用时仍然成功。
""",
    "Q06": """你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`halt_docket` 已有票面达到上限时仍进入 `run_state='paused'`；`halt_mark` 没有写成 0；`pause_slot` 使用余量而不是倒序槽；以 `order="state_first"` 调用时仍成功。
""",
    "Q07": """你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`admission_counter` 的 `claim_stamp` 是连续整数而不是奇数戳，`hop_ordinal` 到达上限后仍返回旧行；`entry_docket` 没有票面也进入 `edge_state='blocked'`，`admit_slot` 使用余量；以 `order="state_first"` 调用时仍成功。
""",
    "Q08": """你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`schema_slot` 与 `schema_major` / `schema_minor` 的约定槽不一致；槽为 0 时仍然封存；`schema_try=4` 时槽与尝试次数漂移仍未拒绝；以 `order="minor_first"` 调用时仍然成功。
""",
}


def rc01_source(d: dict, fixed: bool) -> str:
    body = (
        "        row = self.rows.get(key)\n"
        "        if order == \"dedupe_first\":\n"
        "            if row is not None:\n"
        "                raise ContractError(self.ORDER)\n"
        "        c = row[self.COUNT] if row else 0\n"
        "        if c >= self.LIMIT:\n"
        "            self.last = 2 * self.LIMIT - 1\n"
        "            raise ContractError(self.CEILING)\n"
        "        if row is not None and row[self.STAMP] != 2 * c + 1:\n"
        "            raise ContractError(self.STAMP_ERR)\n"
        "        c += 1\n"
        "        new = {self.COUNT: c, self.STAMP: 2 * c + 1}\n"
        "        self.rows[key] = new\n"
        "        return new\n"
    ) if fixed else (
        "        row = self.rows.get(key)\n"
        "        if order == \"dedupe_first\" and row is not None:\n"
        "            return row\n"
        "        c = row[self.COUNT] if row else 0\n"
        "        if c >= self.LIMIT:\n"
        "            self.last = 2 * self.LIMIT - 1\n"
        "            raise ContractError(\"limit reached\")\n"
        "        if row is not None and row[self.STAMP] != 2 * c + 1:\n"
        "            raise ContractError(\"stamp mismatch\")\n"
        "        c += 1\n"
        "        new = {self.COUNT: c, self.STAMP: c + 1}\n"
        "        self.rows[key] = new\n"
        "        return new\n"
    )
    return f'''class RC01Store:
    """Synthetic retry register; repository contract is described in README comments."""
    LIMIT = {d["limit"]}
    COUNT = "{d["count"]}"
    STAMP = "{d["stamp"]}"
    LAST = "{d["last"]}"
    CEILING = "{d["ceiling"]}"
    ORDER = "{d["order"]}"
    STAMP_ERR = "{d["stamp_err"]}"

    def __init__(self):
        self.rows = {{}}
        self.last = None

    def seed(self, key, count, stamp=None):
        row = {{self.COUNT: count}}
        if stamp is not None:
            row[self.STAMP] = stamp
        self.rows[key] = row
        return row

    def handle(self, key, order="limit_first"):
        # Repository contract: dedupe_first must raise ORDER; successful stamp is 2*c+1;
        # CEILING / ORDER / STAMP_ERR are three distinct codes.
{body}'''


def rc02_source(d: dict, fixed: bool) -> str:
    body = (
        "        if order == \"minor_first\":\n"
        "            raise ContractError(self.AXIS)\n"
        "        if declared_major != payload_major:\n"
        "            raise ContractError(self.MAJOR)\n"
        "        if declared_minor != payload_minor:\n"
        "            raise ContractError(self.MINOR)\n"
        "        slot = (declared_major * self.K + declared_minor) % self.M\n"
        "        if slot == 0:\n"
        "            raise ContractError(self.ZERO)\n"
        "        if try_n > self.T and slot != (try_n * self.S) % self.M:\n"
        "            raise ContractError(self.DRIFT)\n"
        "        self.slot = slot\n"
        "        self.phase = \"sealed\"\n"
        "        return slot\n"
    ) if fixed else (
        "        if order == \"minor_first\":\n"
        "            if declared_minor != payload_minor:\n"
        "                raise ContractError(\"minor\")\n"
        "            if declared_major != payload_major:\n"
        "                raise ContractError(\"major\")\n"
        "        else:\n"
        "            if declared_major != payload_major:\n"
        "                raise ContractError(\"major\")\n"
        "            if declared_minor != payload_minor:\n"
        "                raise ContractError(\"minor\")\n"
        "        slot = (declared_major + declared_minor) % self.M\n"
        "        self.slot = slot\n"
        "        self.phase = \"sealed\"\n"
        "        return slot\n"
    )
    return f'''class RC02Manifest:
    """Synthetic manifest seal; K/M/T/S and codes are repository constants."""
    K = {d["K"]}
    M = {d["M"]}
    T = {d["T"]}
    S = {d["S"]}
    MAJOR = "{d["major"]}"
    MINOR = "{d["minor"]}"
    ZERO = "{d["zero"]}"
    DRIFT = "{d["drift"]}"
    AXIS = "{d["axis"]}"

    def __init__(self):
        self.slot = None
        self.phase = "staged"

    def seal(self, declared_major, declared_minor, payload_major, payload_minor,
             try_n=0, order="major_first"):
        # Repository contract: slot=(major*K+minor)%M; slot 0 is rejected;
        # try>T must satisfy the second expression; minor_first is an axis error.
{body}'''


def rc03_source(d: dict, fixed: bool) -> str:
    body = (
        "        n = sum(1 for t in self.tickets if t[\"key\"] == key)\n"
        "        if order == \"state_first\":\n"
        "            raise ContractError(self.ORDER)\n"
        "        if n >= self.LIMIT:\n"
        "            self.marks[key] = 0\n"
        "            raise ContractError(self.QUOTA)\n"
        "        if not reason or not evidence:\n"
        "            raise ContractError(self.PROOF)\n"
        "        slot = 2 * (self.LIMIT - n) - 1\n"
        "        if slot <= 0:\n"
        "            self.marks[key] = 0\n"
        "            raise ContractError(self.QUOTA)\n"
        "        ticket = {\"key\": key, self.REASON: reason, self.EVIDENCE: evidence, self.SLOT: slot}\n"
        "        self.tickets.append(ticket)\n"
        "        self.state = \"held\"\n"
        "        return ticket\n"
    ) if fixed else (
        "        n = sum(1 for t in self.tickets if t[\"key\"] == key)\n"
        "        if order == \"state_first\":\n"
        "            self.state = \"held\"\n"
        "            ticket = {\"key\": key, self.REASON: reason, self.EVIDENCE: evidence, self.SLOT: self.LIMIT - n}\n"
        "            self.tickets.append(ticket)\n"
        "            return ticket\n"
        "        if n >= self.LIMIT:\n"
        "            raise ContractError(\"quota\")\n"
        "        if not reason or not evidence:\n"
        "            raise ContractError(\"proof\")\n"
        "        ticket = {\"key\": key, self.REASON: reason, self.EVIDENCE: evidence, self.SLOT: self.LIMIT - n}\n"
        "        self.tickets.append(ticket)\n"
        "        self.state = \"held\"\n"
        "        return ticket\n"
    )
    return f'''class RC03Gate:
    """Synthetic admission gate; ticket must precede state and quota is strict."""
    LIMIT = {d["limit"]}
    REASON = "{d["reason"]}"
    EVIDENCE = "{d["evidence"]}"
    SLOT = "{d["slot"]}"
    MARK = "{d["mark"]}"
    STATE = "{d["state"]}"
    QUOTA = "{d["quota"]}"
    ORDER = "{d["order"]}"
    PROOF = "{d["proof"]}"

    def __init__(self):
        self.tickets = []
        self.state = "pending"
        self.marks = {{}}

    def enter(self, key, reason, evidence, order="ticket_first"):
        # Repository contract: slot=2*(limit-n)-1; quota writes mark 0 and keeps state;
        # state_first is an order error and must roll back.
{body}'''


def make_app(qid: str, fixed: bool) -> str:
    q = QUESTIONS[qid]
    parts = ["from __future__ import annotations\n", "class ContractError(Exception):\n    pass\n"]
    if q["rc01"]:
        parts.append(rc01_source(RC01[q["rc01"]], fixed))
    if q["rc02"]:
        parts.append(rc02_source(RC02[q["rc02"]], fixed))
    if q["rc03"]:
        parts.append(rc03_source(RC03[q["rc03"]], fixed))
    return "\n\n".join(parts).rstrip() + "\n"


def rc01_tests(d: dict) -> str:
    return f'''class TestRC01(unittest.TestCase):
    def test_A1_D1_{d["qid"]}(self):
        s = app.RC01Store()
        s.seed("k", {d["limit"]}, {2*d["limit"]+1})
        with self.assertRaisesRegex(app.ContractError, "^{d["order"]}$"):
            s.handle("k", order="dedupe_first")
        self.assertIsNone(s.last)
        self.assertEqual(s.rows["k"][s.STAMP], {2*d["limit"]+1})

    def test_A1_D2_{d["qid"]}(self):
        s = app.RC01Store()
        s.seed("k", 0, 1)
        row = s.handle("k")
        self.assertEqual(row[s.COUNT], 1)
        self.assertEqual(row[s.STAMP], 3)
        row2 = s.handle("k")
        self.assertEqual(row2[s.STAMP], 5)

    def test_A1_D3_{d["qid"]}(self):
        s = app.RC01Store()
        s.seed("k", {d["limit"]}, {2*d["limit"]+1})
        with self.assertRaisesRegex(app.ContractError, "^{d["ceiling"]}$"):
            s.handle("k")
        self.assertEqual(s.last, {2*d["limit"]-1})
        s2 = app.RC01Store()
        s2.seed("k", 0, 4)
        with self.assertRaisesRegex(app.ContractError, "^{d["stamp_err"]}$"):
            s2.handle("k")
        s3 = app.RC01Store()
        s3.seed("k", {d["limit"]}, {2*d["limit"]+1})
        with self.assertRaisesRegex(app.ContractError, "^{d["order"]}$"):
            s3.handle("k", order="dedupe_first")
'''

def rc02_tests(d: dict) -> str:
    zm, zn = d["zero_sample"]
    dm, dn = d["drift_sample"]
    sm, sn, expected = d["slot_sample"]
    return f'''class TestRC02(unittest.TestCase):
    def test_A2_D1_{d["qid"]}(self):
        m = app.RC02Manifest()
        slot = m.seal({sm}, {sn}, {sm}, {sn}, 0)
        self.assertEqual(slot, {expected})
        self.assertEqual(m.slot, {expected})
        self.assertEqual(m.phase, "sealed")

    def test_A2_D2_{d["qid"]}(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^{d["zero"]}$"):
            m.seal({zm}, {zn}, {zm}, {zn}, 0)
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")

    def test_A2_D3_{d["qid"]}(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^{d["drift"]}$"):
            m.seal({dm}, {dn}, {dm}, {dn}, {d["drift_try"]})
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")

    def test_A2_D4_{d["qid"]}(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^{d["axis"]}$"):
            m.seal(1, 1, 1, 1, 0, order="minor_first")
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")
'''

def rc03_tests(d: dict) -> str:
    return f'''class TestRC03(unittest.TestCase):
    def test_A3_D1_{d["qid"]}(self):
        g = app.RC03Gate()
        t = g.enter("k", "r", "e")
        self.assertEqual(t[g.SLOT], {2*d["limit"]-1})
        g2 = app.RC03Gate()
        for _ in range({d["limit"]-1}):
            g2.tickets.append({{"key": "k"}})
        t2 = g2.enter("k", "r", "e")
        self.assertEqual(t2[g.SLOT], 1)

    def test_A3_D2_{d["qid"]}(self):
        g = app.RC03Gate()
        for _ in range({d["limit"]}):
            g.tickets.append({{"key": "k"}})
        with self.assertRaisesRegex(app.ContractError, "^{d["quota"]}$"):
            g.enter("k", "r", "e")
        self.assertEqual(g.marks["k"], 0)
        self.assertEqual(g.state, "pending")
        self.assertEqual(len(g.tickets), {d["limit"]})

    def test_A3_D3_{d["qid"]}(self):
        g = app.RC03Gate()
        with self.assertRaisesRegex(app.ContractError, "^{d["order"]}$"):
            g.enter("k", "r", "e", order="state_first")
        self.assertEqual(g.state, "pending")
        self.assertEqual(g.tickets, [])
'''

def make_tests(qid: str) -> str:
    q = QUESTIONS[qid]
    parts = ["from __future__ import annotations\nimport unittest\nimport app\n"]
    if q["rc01"]:
        d = dict(RC01[q["rc01"]], qid=qid)
        parts.append(rc01_tests(d))
    if q["rc02"]:
        d = dict(RC02[q["rc02"]], qid=qid)
        parts.append(rc02_tests(d))
    if q["rc03"]:
        d = dict(RC03[q["rc03"]], qid=qid)
        parts.append(rc03_tests(d))
    return "\n\n".join(parts).rstrip() + "\n"


def write_question(qid: str) -> None:
    qdir = ROOT / "questions" / qid
    repo = qdir / "repo"
    (repo / "tests").mkdir(parents=True, exist_ok=True)
    (repo / "app.py").write_text(make_app(qid, False), encoding="utf-8")
    (repo / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "tests" / "test_harness_smoke.py").write_text(
        "import unittest\n\nclass HarnessSmoke(unittest.TestCase):\n"
        "    def test_python_and_unittest_are_runnable(self):\n"
        "        self.assertEqual(1 + 1, 2)\n",
        encoding="utf-8",
    )
    (qdir / "prompt.md").write_text(PROMPTS[qid], encoding="utf-8")
    ref = ROOT / "reference" / qid
    ref.mkdir(parents=True, exist_ok=True)
    (ref / "app.py").write_text(make_app(qid, True), encoding="utf-8")
    h = ROOT / "hidden" / qid
    h.mkdir(parents=True, exist_ok=True)
    (h / "test_contract.py").write_text(make_tests(qid), encoding="utf-8")


def main() -> None:
    for old in ["questions", "hidden", "reference", "prompts"]:
        p = ROOT / old
        if p.exists():
            shutil.rmtree(p)
    for qid in QUESTIONS:
        write_question(qid)
    print("BUILT", len(QUESTIONS), "questions")
    for qid in QUESTIONS:
        print(qid, "app", (ROOT / "questions" / qid / "repo" / "app.py").stat().st_size,
              "tests", (ROOT / "hidden" / qid / "test_contract.py").stat().st_size)


if __name__ == "__main__":
    main()
