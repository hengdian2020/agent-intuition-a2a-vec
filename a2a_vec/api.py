"""Local R3 experience registry. Only the operator's pinned catalog can grant a capability.

A query is a verified snapshot. It never executes retrieved text or promotes hints.
Each command bundle is one chain entry, including on the JSONL backend.
"""
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import time

from .anchors import AnchorVerifier
from .backends import open_store
from .epistemic import authority_key, is_dead
from .hard_rule.match import RuleMatcher
from .hard_rule.registry import RuleRegistry, default_assertion_index_path
from .hard_rule.schema import Evidence, HardRule, HardRuleError, RuleKey
from .hard_rule.store_lock import GENESIS_SHA256, canonical_json, _unique, _invalid_number
from .router import A2AVecRouter
from .schema import A2AVecPacket, ActHeader, EpiHeader, Payload, RelHeader, SemHeader, VecHeader
from .simhash import compute_simhash
from .store import EventStore

INDEX_SHA = "c8b6173307cc2b7e759741fd0ff2a76d41ce2be7443dd07758462c5d6084ddbc"


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _text(value):
    return type(value) is str and value and value == value.strip()


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def _sha(data):
    return sha256(data).hexdigest()


def _clock(now):
    ts = int(time.time()) if now is None else now
    _require(type(ts) is int and 0 <= ts <= 253402300799, "invalid UTC time")
    return ts


def _read_catalog(path, pin):
    path = Path(path)
    data = path.read_bytes()
    _require(_sha(data) == pin, "catalog digest mismatch")
    doc = json.loads(data, object_pairs_hook=_unique, parse_constant=_invalid_number)
    _require(type(doc) is dict and doc.keys() == {"items","gate_sha256","purpose"}
             and doc["purpose"] in ("example","local") and type(doc["items"]) is list, "invalid catalog")
    gate = path.with_name("GATE_SUMMARY.tsv").read_bytes()
    _require(_sha(gate) == doc["gate_sha256"], "gate artifact changed")
    rows = csv.reader(io.StringIO(gate.decode()), delimiter="\t", strict=True)
    _require(next(rows, []) == "case base_rc ref_rc base_unittest_rc ref_unittest_rc".split(), "gate header")
    passed = set()
    seen = set()
    for row in rows:
        _require(len(row)==5 and row[0] not in seen, "ambiguous gate")
        seen.add(row[0])
        if row[1:] == ["1","0","1","0"]:
            passed.add(row[0])
    registry = RuleRegistry()
    _require(_sha(Path(default_assertion_index_path()).read_bytes()) == INDEX_SHA, "assertion index changed")
    items = {}
    for item in doc["items"]:
        fields = "id layer domain contract case trigger text scope start end".split()
        _require(type(item) is dict and item.keys() == set(fields) and all(_text(item[k]) for k in fields[:7]),
                 "invalid catalog item")
        _require(item["case"] in passed and item["id"] not in items and item["layer"] in ("hard","soft"),
                 "missing paired evidence or duplicate id")
        _require(_clock(item["start"]) + 2 <= _clock(item["end"]) and None not in (item["start"],item["end"]),
                 "invalid validity interval")
        carrier = registry.scope_for(item["domain"], item["contract"], ("python",), (item["case"],))
        key = RuleKey(item["domain"], item["trigger"], carrier)
        src = registry.adapters.verify("gate_summary",dict(source_type="sealed_receipt",
                                       adapter_version="v1", base_rc=1, ref_rc=0))
        stamp = _iso(item["start"])
        proof = Evidence(src,doc["gate_sha256"],"GATE_SUMMARY.tsv",carrier.assertion_ids,stamp,stamp)
        rule = HardRule(key,item["scope"],proof,stamp,_iso(item["end"]))
        items[item["id"]] = item, rule
    _require(items, "empty catalog")
    return doc["purpose"], items


def _packet(item):
    start = item["start"]
    ttl = item["end"] - start
    header = VecHeader(SemHeader((1, int(item["contract"][-2:])),compute_simhash(item["trigger"])),
                       EpiHeader(.95, ttl=ttl, half_life=max(1, ttl//2),max_lifetime=ttl,r_lsh=10),
                       RelHeader("ASSERT"), ActHeader("FACT"))
    return A2AVecPacket(item["id"], "catalog", header, Payload(item["text"]), start,start,start)


class Experience:
    """Use a trusted pin obtained independently. 'now' is for offline replay and tests."""
    def __init__(self, path, catalog, pin, *, expected_head=None):
        self.purpose, self._items = _read_catalog(catalog,pin)
        self._pin = pin
        self._store = open_store(path)
        self._head = expected_head
        self._reload()

    def _reload(self):
        rows = self._store.verify(expected_head=self._head)
        self._status, self._reviews, self._last = {}, {}, 0
        for row in rows:
            self._apply(row.payload)
        self._head = rows[-1].entry_sha256 if rows else GENESIS_SHA256
        self._rows = rows

    def _apply(self, event):
        _require(event.keys()=={"catalog","at","commands"} and event["catalog"]==self._pin,
                 "different catalog or malformed event")
        at = _clock(event["at"])
        _require(event["at"] is not None and at >= self._last and type(event["commands"]) is list
                 and event["commands"], "invalid command batch or clock reversal")
        for cmd in event["commands"]:
            _require(type(cmd) is dict and cmd.keys()=={"op","id","reason","request"}
                     and _text(cmd["reason"]) and _text(cmd["id"]) and cmd["id"] in self._items, "invalid command")
            op, uid, request = cmd["op"], cmd["id"], cmd["request"]
            item, rule = self._items[uid]
            status = self._status.get(uid)
            live = item["start"] <= at <= item["end"] and (item["layer"]=="hard" or not is_dead(_packet(item),at))
            if op in ("agree","conflict"):
                _require(live and status=="active" and item["layer"]=="soft" and _text(request)
                         and request not in self._reviews, "invalid or duplicate shadow review")
                self._reviews[request]=op
                if op=="conflict":
                    self._status[uid]="frozen"
                continue
            _require(request is None, "review id only valid for a review")
            if op in ("ingest","rollback"):
                _require(live and status == (None if op=="ingest" else "frozen"), "not eligible for activation")
                if item["layer"] == "hard":
                    for other, state in self._status.items():
                        old, previous = self._items[other]
                        _require(state!="active" or old["layer"]!="hard" or old["end"]<at or
                                 previous.rule_key.scope != rule.rule_key.scope, "conflicting hard scope")
                self._status[uid]="active"
            elif op=="freeze" and status=="active":
                self._status[uid]="frozen"
            elif op=="retract" and status in ("active","frozen"):
                self._status[uid]="revoked"
            else:
                raise ValueError("invalid transition or terminal ID")
        self._last = at

    def _write(self,commands,now):
        event = dict(catalog=self._pin, at=_clock(now), commands=commands)
        self._reload()
        try:
            self._apply(event)
            row, = self._store.append_many([event],expected_head=self._head)
        except Exception:
            self._reload()
            raise
        self._head = row.entry_sha256
        return {"seq":row.seq,"head":self._head,"purpose":self.purpose}

    @staticmethod
    def _cmd(op,uid,reason,request=None):
        return dict(op=op,id=uid,reason=reason,request=request)

    def ingest(self, *ids, now=None):
        return self._write([self._cmd("ingest",i,"pinned evidence") for i in ids],now)

    def freeze(self, uid, reason, *, now=None):
        return self._write([self._cmd("freeze",uid,reason)],now)

    def retract(self, uid, reason, *, now=None):
        return self._write([self._cmd("retract",uid,reason)],now)

    def rollback(self, uid, reason, *, now=None):
        """Undo a freeze only. Do not delete history, renew validity, or revive revoked IDs."""
        return self._write([self._cmd("rollback",uid,reason)],now)

    def review(self, uid, request, outcome, reason, *, now=None):
        _require(outcome in ("agree","conflict"), "invalid review outcome")
        return self._write([self._cmd(outcome,uid,reason,request)],now)

    def audit(self, *, now=None, history=False):
        self._reload()
        at = _clock(now)
        _require(at>=self._last,"clock reversal")
        states = dict(self._status)
        for uid, state in self._status.items():
            item, _ = self._items[uid]
            if state=="active" and at>item["end"]:
                states[uid]="expired"
            elif state=="active" and item["layer"]=="soft" and is_dead(_packet(item),at):
                states[uid]="cold"
        result = dict(head=self._head,catalog=self._pin,purpose=self.purpose,entries=len(self._rows),
                      states=states,reviews=len(self._reviews),conflicts=list(self._reviews.values()).count("conflict"))
        if history:
            result["history"]=[r.as_dict() for r in self._rows]
        return result

    def query(self, domain, contract, case, trigger, scope, *, now=None):
        at = _clock(now)
        snapshot = self.audit(now=at)
        _require(all(_text(q) for q in (domain,contract,case,trigger)) and type(scope) is dict
                 and scope and all(_text(k) for k in scope), "invalid query")
        registry = RuleRegistry()
        ref = registry.scope_for(domain,contract,("python",),(case,))
        exact = RuleKey(domain,trigger,ref)
        soft = EventStore()
        hard = []
        for uid,status in snapshot["states"].items():
            item,rule = self._items[uid]
            if (status!="active" or rule.rule_key.scope!=ref or
                    canonical_json(scope)!=canonical_json(item["scope"])):
                continue
            if item["layer"]=="hard":
                registry.register(rule)
                if rule.rule_key==exact:
                    RuleMatcher(registry).match(exact,scope,as_of=_iso(at))
                    hard.append(dict(id=uid,text=item["text"],evidence=rule.evidence.source_sha256))
            else:
                soft.packets[uid]=_packet(item)
        hits = A2AVecRouter(soft,AnchorVerifier({})).query((1,int(contract[-2:])),compute_simhash(trigger),at)
        hints = [dict(id=p.id,text=p.payload.assertion,confidence=authority_key(p,at)[1]) for p in hits]
        return dict(hard=hard, suggestions_only=hints, route="exact" if hard else "system2",
                    head=self._head, purpose=self.purpose)
