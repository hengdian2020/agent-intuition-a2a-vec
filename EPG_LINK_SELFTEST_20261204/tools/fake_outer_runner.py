#!/usr/bin/env python3
"""Local-fake outer_runner for EPG link selftest.

This wrapper loads the *real* outer_runner.py, then replaces only the model
transport (`settings` + `run_session`) with a deterministic local fixture.
It never reads EPG_API_KEY and never calls urllib/HTTP.

The real outer_runner remains responsible for request construction, report
artifacts, transcript, and the record_run.py invocation. The fake response is
marked fixture=true in fixture_response.json; it is not a model output.
"""
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path("/Users/apple/.sclaw/workspace/agent_sop")
MODULE = REPO / "eval" / "validators" / "outer_runner.py"
CLAIM = Path(os.environ["SELFTEST_CLAIM"])


def load_real_module():
    spec = importlib.util.spec_from_file_location("outer_runner_selftest", str(MODULE))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    or_mod = load_real_module()

    def fake_settings():
        # No environment credential is read. This value is never sent anywhere.
        return ("http://127.0.0.1:9/local-fixture", "LOCAL_FIXTURE_NO_KEY", "SCNet-Max")

    def forbidden_post(*_args, **_kwargs):
        raise AssertionError("network transport must not be called in fixture mode")

    def fake_run_session(base_dir, prompt, base, key, model, max_turns, timeout,
                         post_fn=None, sandbox=None):
        report_dir = Path(base_dir)
        shutil.copyfile(str(CLAIM), str(report_dir / "claim.json"))
        calls = []
        # C@retrieval_off: a failed read attempt makes postrun's
        # retrieval_off_effective a real observation rather than a default.
        if os.environ.get("SELFTEST_ARM", "").endswith("retrieval_off"):
            calls = [{
                "turn": 1,
                "name": "read_file",
                "args": {"path": "skills/probation/skill_001_monthly_close_recon.md"},
                "ok": False,
                "result": "ERROR: 文件不存在（本地夹具，未执行工具）",
            }]
        response = {
            "fixture": True,
            "not_a_model_response": True,
            "note": "本地确定性假响应；不经过 outer_runner 的真实网络路径",
            "prompt_sha256": __import__("hashlib").sha256(prompt.encode("utf-8")).hexdigest(),
            "steps": 2,
            "tokens": 321,
            "model_observed": "SCNet-Max",
        }
        (report_dir / "fixture_response.json").write_text(
            json.dumps(response, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("[local_fixture] fixture=true steps=2 tokens=321 network=false")
        return {
            "tokens": 321,
            "steps": 2,
            "model_observed": "SCNet-Max",
            "models": ["SCNet-Max"],
            "transcript": [{"turn": 1, "finish": "fixture_stop", "tokens_total": 321}],
            "tool_calls": calls,
        }

    or_mod.settings = fake_settings
    or_mod.run_session = fake_run_session
    or_mod.post = forbidden_post
    or_mod.sandbox_prefix = lambda *a, **k: []
    return or_mod.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
