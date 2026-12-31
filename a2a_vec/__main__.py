"""Single-process local CLI. The bundled catalog and demo are illustrative R3 fixtures."""
import argparse
import json
from pathlib import Path
import sqlite3
import tempfile
from .api import Experience
from .hard_rule.schema import HardRuleError
from .hard_rule.store_lock import _unique, _invalid_number
from .report import report
from .showcase import run_showcase

EXAMPLE = Path(__file__).with_name("example")/"catalog.json"
PIN = "123eb01ae3c228769659d8799b5b037819a5802c7c03105b6fc0efc230f4a3cf"
QUERY = dict(domain="retry",contract="RC-01",case="Q01",trigger="retry stamp",scope={"limit":3})


def demo():
    with tempfile.TemporaryDirectory() as folder:
        at = 1797552000
        result = {}
        for ext in ("jsonl","sqlite"):
            e = Experience(Path(folder)/("events."+ext), EXAMPLE, PIN)
            e.ingest("q01-rule","q01-hint",now=at)
            before = e.query(**QUERY,now=at)
            e.review("q01-hint","demo-1","conflict","example adverse review",now=at)
            e.freeze("q01-rule","investigate",now=at)
            frozen = e.query(**QUERY,now=at)
            e.rollback("q01-rule","evidence rechecked",now=at)
            restored = e.query(**QUERY,now=at)
            e.retract("q01-rule","contract retired",now=at)
            final = e.query(**QUERY,now=at)
            if (len(before["hard"])!=1 or len(before["suggestions_only"])!=1 or frozen["hard"]
                or frozen["suggestions_only"] or restored["hard"]!=before["hard"] or final["hard"]):
                raise RuntimeError("demo invariant failure")
            result[ext]=dict(routes=[r["route"] for r in (before,frozen,restored,final)],snapshot=e.audit(now=at))
        if result["jsonl"]!=result["sqlite"]:
            raise RuntimeError("backend divergence")
        return dict(backend_parity=True,example_query=before,**result["sqlite"])


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",default="experience.sqlite")
    parser.add_argument("--catalog",type=Path)
    parser.add_argument("--pin",help="independently trusted SHA-256 of the catalog")
    parser.add_argument("--head",help="last externally saved ledger digest")
    actions=parser.add_subparsers(dest="action",required=True)
    actions.add_parser("demo")
    actions.add_parser("showcase", help="Run 30-second multi-step Google A2A + MCP + C2C governance showcase")
    actions.add_parser("ingest").add_argument("ids",nargs="+")
    q=actions.add_parser("query")
    for key,default in QUERY.items():
        q.add_argument("--"+key,default=json.dumps(default) if key=="scope" else default)
    for op in ("freeze","retract","rollback","review"):
        p=actions.add_parser(op)
        p.add_argument("id")
        p.add_argument("--reason",required=True)
        if op=="review":
            p.add_argument("--request",required=True)
            p.add_argument("--outcome",required=True,choices=("agree","conflict"))
    actions.add_parser("audit").add_argument("--history",action="store_true")
    p=actions.add_parser("report")
    p.add_argument("records")
    p.add_argument("pairs")
    p.add_argument("--telemetry")
    a=parser.parse_args(argv)
    try:
        if a.action=="demo":
            result=demo()
        elif a.action=="showcase":
            result=run_showcase()
        elif a.action=="report":
            result=report(a.records,a.pairs,a.telemetry)
        else:
            if (a.catalog is None)!=(a.pin is None):
                parser.error("--catalog and --pin must be supplied together")
            if a.action!="ingest" and not Path(a.db).is_file():
                parser.error("ledger missing")
            e=Experience(a.db,a.catalog or EXAMPLE,PIN if a.catalog is None else a.pin,expected_head=a.head)
            if a.action=="ingest":
                result=e.ingest(*a.ids)
            elif a.action=="query":
                result=e.query(a.domain,a.contract,a.case,a.trigger,json.loads(a.scope,object_pairs_hook=_unique,
                                                                              parse_constant=_invalid_number))
            elif a.action=="review":
                result=e.review(a.id,a.request,a.outcome,a.reason)
            elif a.action=="audit":
                result=e.audit(history=a.history)
            else:
                result=getattr(e,a.action)(a.id,a.reason)
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    except (ValueError,HardRuleError,RuntimeError,sqlite3.Error,OSError,OverflowError,TypeError) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    main()
