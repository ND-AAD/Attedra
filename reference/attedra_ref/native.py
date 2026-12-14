"""Local PostgreSQL reference for typed quad operations, with reproducible admission.

Use an isolated quad_schema.sql and a connection per writer. Calls without batch()
are transactions (savepoints inside an existing caller transaction). Writers at
READ COMMITTED acquire a table lock before loading the account. No time is ever
inferred from the order of rows, lock acquisition or an admission number.
"""

from contextlib import contextmanager
from copy import copy, deepcopy
from dataclasses import dataclass, field, replace
from functools import partial
from secrets import token_hex

from . import adapter, chain_history, dependencies, maintenance
from .chains import as_ref, validate_values
from .design import Design, Quad, Selector, _typed, contains_carry
from .errors import WriteError
from .native_codec import digest, pack, unpack
from .native_wire import withdrawal_target
from .values import iter_refs, parse_json_text, to_json_text

MUTATIONS = frozenset(
    """
declare state connection withdraw consider retire direct cancel release request
correct issue distribute support review register
""".split()
)
READS = frozenset(
    """
exact selection standing adoption difference drift outstanding requirement_conflicts
read inventory compare compare_designs answer simulate history transition_check
participant governing combinations_due work_address delta masked outcomes
""".split()
)
UNSET = object()
ZERO = "0" * 64
PREFIX = "@attedra/"
# Part of the chained receipt only. Absence identifies the original reader's
# projection and validation rules, never a mode selectable by a wire caller.
RECORD_PROFILE = "0.3.3"  # Retain the ordinary projection for earlier receipts.
COLUMNS = (
    'item_id,context_id,source_id,option_id,origin_format,"values",admission,receipt'
)


def require(ok, code="admission_unverified"):
    if not ok:
        raise WriteError(code)


def item(name):
    return {"@ref": "item", "id": name}


def _target(need, design=None):
    # Numbered units point to the directive that first created them. A wire
    # expectation is a real base assertion and never a Design event.
    if design is not None and need.expectation.ref not in design._events:
        return need.expectation.ref
    field = need.field
    return Quad(
        field.item, PREFIX + "expect/" + digest(need.expectation), field.source, None
    )


def _record(e, design, *, rows=None, legacy_targets=False):
    """Public values for typed calls. A missing design reproduces old dev1 receipts."""
    op, data = e.op, e.data
    if op == "state":
        return data
    if op == "review" and "detection" in data:
        detection = data["detection"]
        return {
            "@action": "review",
            "@basis": detection["@basis"],
            "@frame": detection["@frame"],
            "@x-detection": detection,
        }
    if op == "direct":
        targets, required = {}, []
        basis = set(data.basis)
        for n in data.needs:
            origins = sorted(n.proposed.origins, key=repr)
            origin = as_ref(origins[0])
            if design is not None:
                basis.update(origins)
                if len(origins) > 1:
                    origin = [as_ref(s) for s in origins]
            if n.proposed.state in ("stated", "removed") and not n.field.edge:
                q = _target(n, None if legacy_targets else design)
                targets.setdefault(q, []).append(n.field.prop)
                required.append(
                    {"from": origin, "expectation": as_ref(Selector(q, n.field.prop))}
                )
            elif design is None:
                required.append({"from": origin, "act": pack(n.field)})
            else:
                if n.field.edge:
                    act = {
                        "kind": "connect" if n.proposed.value else "disconnect",
                        "connection": {
                            "@ref": "connection",
                            "from": n.field.item,
                            "to": n.field.source,
                        },
                    }
                else:
                    target = withdrawal_target(design, n.field, e.at)
                    act = {"kind": "withdraw", "target": as_ref(target)}
                required.append({"from": origin, "act": act})
        # A second directive may share just one property of a larger row.
        # A whole-row support would also claim the unrelated properties.
        supports = []
        for q, props in targets.items():
            value = rows[q][1] if rows is not None and q in rows else None
            if value is not None and set(props) != set(value):
                supports.extend(as_ref(Selector(q, prop)) for prop in props)
            else:
                supports.append(as_ref(Selector(q)))
        result = {
            "@action": "direct_option",
            "@option": item(data.line),
            "@project": item(data.project),
            "@targets": supports,
            "@requires": required,
            "@basis": [as_ref(b) for b in sorted(basis, key=repr)],
            "@frame": {
                "cutoff": e.at,
                "perspective": "record",
                "design": {
                    "mode": "option",
                    "project": data.project,
                    "option": data.line,
                },
            },
        }
        if design is not None:
            frame = result["@frame"]
            frame["scope"] = item(data.project)
            frame["design"]["option"] = (
                design._line(data.line, e.at)["source"] or data.line
            )
        return result
    if op == "declare":
        if data["source"]:
            return {
                "@action": "declare_sub_option",
                "@project": item(data["project"]),
                "@from_option": item(data["source"]),
                "@takes": [as_ref(b) for b in sorted(data["takes"], key=repr)],
            }
        body = {"@parents": [item(p) for p in sorted(data["parents"])]}
        if data["combination"]:
            return dict(
                body,
                **{"@action": "declare_combination", "@project": item(data["project"])},
            )
        return dict(body, **{"@action": "declare_option", "@set": item(data["group"])})
    if op == "connection":
        return {
            "@action": "connect" if data[2] else "disconnect",
            "@connection": {"@ref": "connection", "from": data[0], "to": data[1]},
        }
    if op == "register":
        return {
            "@action": "register_selection",
            "@project": item(data[0]),
            "@members": [item(p) for p in sorted(data[1])],
        }
    if op == "issue":
        return {"@published": True, "@distribution": [item(p) for p in sorted(data)]}
    if op == "consider":
        return {
            "@action": "consider",
            "@takes": [as_ref(x) for x in sorted(data, key=repr)],
        }
    if op == "retire":
        return {
            "@action": "retire_option",
            "@basis": [as_ref(x) for x in sorted(data, key=repr)],
        }
    return {"@action": op, "@x-typed": pack(data)}


def _complete_record(event, design, body):
    """Serialize typed evidence which earlier readers kept only in the receipt."""
    if event.after is not None and body is not None:
        # Whole-Item removal has no slot for @after (§13.11). Its full
        # command receipt still preserves any explicit ordering evidence.
        body = {**body, "@after": as_ref(Selector(event.after))}
    if event.op != "direct" or not event.data.by:
        return body
    # Use the same selection as Design._difference, before applying any
    # decisions. A field already matching its issuer produces no Need.
    positions = design._compose(event.at, event.data.named)
    basis = set(event.data.basis)
    for need in event.data.needs:
        basis.update(need.proposed.origins)
    bindings = []
    for key, issuer in sorted(event.data.by.items(), key=lambda pair: repr(pair[0])):
        (position,) = positions[key]
        origins = sorted(
            (s for s in position.origins if s.ref.option is not None), key=repr
        )
        basis.update(origins)
        # One binding names one field. Keep all coequal origins in the basis.
        source = next(
            (
                s
                for s in origins
                if (s.ref.item, s.ref.source, s.prop)
                == (key.item, key.source, key.prop)
            ),
            None,
        )
        require(source is not None, "invalid_binding")
        bindings.append({"from": as_ref(source), "by": item(issuer)})
    return {
        **body,
        "@bindings": bindings,
        "@basis": [as_ref(s) for s in sorted(basis, key=repr)],
    }


@dataclass
class Account:
    design: Design = field(default_factory=lambda: Design(maintain=False))
    rows: dict = field(default_factory=dict)
    seq: int = 0
    head: str = ZERO
    projects: set = field(default_factory=set)
    carries: bool = False
    pending: list = field(default_factory=list)
    failed: bool = False
    incremental: bool = True
    clean_append: bool = False
    may_change_control: bool = True
    checkpoints: dict = field(default_factory=dict)
    updated: dict = field(default_factory=dict)
    stored_index: dict = field(default_factory=dict)
    isolated: set = field(default_factory=set)
    indexed: dict = field(default_factory=dict)
    metrics: dict = field(default_factory=dict)
    pairs: set = field(default_factory=set)
    published_units: dict = field(default_factory=dict)
    resolved_units: dict = field(default_factory=dict)

    def validate_selector(self, reference):
        """Resolve the exact quad before inspecting its selected property."""
        target = adapter.quad(reference)
        require(target in self.rows, "unresolved_reference")
        if "support" in reference:
            support = adapter.quad(reference["support"])
            record = self.rows[target][1] or {}
            require(
                support in self.rows
                and record.get("@action") == "direct_option"
                and any(
                    adapter.quad(r) == support
                    and (
                        "property" not in reference
                        or "property" not in r
                        or r["property"] == reference["property"]
                    )
                    for r in record["@targets"]
                ),
                "unresolved_selector",
            )
            target = support
        if "property" in reference:
            prop = reference["property"]
            require(
                prop
                and not prop.startswith("@")
                and prop in (self.rows[target][1] or {}),
                "unresolved_selector",
            )

    def references(self, ref):
        """Walk the submitted values, including the decoded replacement of a correction."""
        if ref.source == PREFIX + "history":
            return
        yield from iter_refs(self.rows[ref][1])
        event = self.design._events.get(ref)
        if event and event.op == "correct":
            yield from iter_refs(event.data["values"])

    def identities(self, refs):
        """Check citations and collect identities for the writer and the replay audit."""
        ids = set(self.projects)
        for q in refs:
            ids.update(filter(None, q))
            for r in self.references(q):
                if r["@ref"] == "item":
                    ids.add(r["id"])
                elif r["@ref"] == "connection":
                    require((r["from"], r["to"]) in self.pairs, "unresolved_reference")
                elif r["@ref"] == "assertion":
                    self.validate_selector(r)
        return ids

    def public_design(self):
        """Expose generated expectations without changing the replay account."""
        if not self.published_units:
            return self.design

        def visible(unit):
            return self.published_units.get(unit, unit)

        def event(e):
            if e.op == "release":
                return replace(e, data=visible(e.data))
            if e.op not in ("direct", "support"):
                return e
            needs = tuple(
                replace(n, expectation=visible(n.expectation)) for n in e.data.needs
            )
            basis = (
                e.data.basis if e.op == "direct" else tuple(map(visible, e.data.basis))
            )
            return replace(e, data=replace(e.data, needs=needs, basis=basis))

        # Preserve distinct corrected and original events. Never cache this
        # projection over the admission account or its maintained periods.
        view = copy(self.design)
        view._events = {k: event(e) for k, e in self.design._events.items()}
        view._account = {k: event(e) for k, e in self.design._account.items()}
        view._snapshots = {}
        view._periods = {}
        return view

    def apply(self, op, args, kwargs, raw=UNSET, stored=None, *, origin_format=None):
        require(op in MUTATIONS or op in ("declare_set", "expectation"))
        current = stored is None or "profile" in stored[2]
        if op == "direct" and raw is UNSET:
            require(kwargs.get("expectations") is None, "use_wire_expectations")
        ref, at = args[:2]
        require(isinstance(ref, Quad) and type(at) is int, "invalid_quad")
        adapter.quad(ref._asdict())
        require(not any(v and v.startswith(PREFIX) for v in ref), "reserved_coordinate")
        previous = self.rows.get(ref)
        # Typed state() is the rule-authoring API. Raw quad admission never
        # selects a vocabulary from the shape of a user's document.
        fmt = origin_format or adapter.NATIVE
        if op == "state":
            values = args[2] if len(args) > 2 else kwargs["values"]
            if raw is UNSET:
                fmt = kwargs.get("origin_format", adapter.CHAIN if contains_carry(values) else adapter.NATIVE)
            require(fmt in (adapter.NATIVE, adapter.CHAIN), "format_mismatch")
            if previous:
                require(previous[0] == fmt, "format_mismatch")
        if op == "correct" and contains_carry(kwargs.get("values")):
            target = args[2] if len(args) > 2 else kwargs["target"]
            original = self.design.exact(target)
            # Corrections retain the target's vocabulary. Enabling a new
            # rule at a 0.2.0 coordinate needs an attributable fresh issue.
            fmt = self.rows[target][0]
            require(fmt == adapter.CHAIN or original.opaque, "format_mismatch")
        if previous:
            require(previous[2] is not None and previous[2]["op"] == op, "occupied")
            if raw is not UNSET or previous[2].get("wire"):
                require(
                    raw is not UNSET
                    and _typed(raw) == _typed(previous[1])
                    and previous[2]["at"] == at,
                    "occupied",
                )
                return ref
        if op == "state":
            if fmt == adapter.CHAIN:
                validate_values(values)
            if values is not None:
                adapter.from_native(dict(ref._asdict(), values=values), origin_format=fmt)
        if op == "correct" and kwargs.get("values") is not None:
            if fmt == adapter.CHAIN:
                validate_values(kwargs["values"])
            adapter.from_native(dict(ref._asdict(), values=kwargs["values"]))
        if op in ("expectation", "declare_set"):
            require(raw is not UNSET)
            result, body = ref, raw
            if op == "declare_set":
                self.projects.add(body["@project"]["id"])
        else:
            if op == "state" and raw is not UNSET:
                result = self.design.state(*args, **kwargs, origin_format=fmt)
            elif op == "direct" and raw is not UNSET:
                # Reconstruct generated units from already verified admissions.
                # The submitted call and its receipt keep their public selectors.
                result = self.design.direct(
                    *args, **kwargs, _resolved_units=self.resolved_units
                )
            else:
                result = getattr(self.design, op)(*args, **kwargs)
            if previous or ref not in self.design._events:
                # Canonical registration may return an existing address (or
                # base) without writing. Such a call cannot own an admission.
                require(stored is None)
                return result
            event = self.design.exact(ref)
            if op == "review" and "detection" in event.data:
                fmt = adapter.CHAIN
            # Before this review the typed projection omitted frame.scope and
            # collapsed coequal origins. Reconstruct that precise shape only for
            # its existing receipts. Both paths still verify the full digest.
            old_projection = (
                stored is not None
                and op == "direct"
                and isinstance(stored[1], dict)
                and isinstance(stored[1].get("@frame"), dict)
                and "scope" not in stored[1]["@frame"]
            )

            def project(**options):
                values = _record(
                    event, None if old_projection else self.design, **options
                )
                return (
                    _complete_record(event, self.design, values) if current else values
                )

            body = (
                project(rows=None if old_projection else self.rows)
                if raw is UNSET
                else raw
            )
            if op in ("declare", "review"):
                self.projects.add(event.data["project"])
            if op == "connection":
                self.projects.add(event.data[0])
                if event.data[2]:
                    self.pairs.add(event.data[:2])
            if op == "direct" and raw is UNSET:
                # Through 0.3.1 a typed directive could publish an extra alias
                # for an explicit wire expectation. Reproduce that exact body
                # only during replay. The full receipt digest is checked below.
                if stored is not None and not old_projection and body != stored[1]:
                    # 0.3.2.dev1 kept the correct identity but always listed
                    # the whole row, even for support of a single property.
                    body = project()
                    if body != stored[1]:
                        body = project(legacy_targets=True)
                for n, entry in zip(event.data.needs, body["@requires"], strict=True):
                    if n.proposed.state in ("stated", "removed") and not n.field.edge:
                        q = adapter.quad(entry["expectation"])
                        if q == n.expectation.ref:
                            continue  # Reuse the exact submitted row, including other properties.
                        val = {n.field.prop: n.proposed.value} if n.field.prop else None
                        # The design model's numbered units stay stable in old
                        # receipts and periods. Resolve the public selector in
                        # either direction, also after cold replay.
                        unit = Selector(q, n.field.prop)
                        if n.expectation.ref in self.design._events:
                            self.published_units[n.expectation] = unit
                        # Accept an old alias for explicit support or release,
                        # without replacing the historical public identity.
                        self.resolved_units[unit] = n.expectation
                        if q not in self.rows:
                            rule = contains_carry(n.proposed.value) and (
                                n.proposed.origins - n.proposed.inert_origins
                            )
                            self.add(q, adapter.CHAIN if rule else adapter.NATIVE, val, None, None)
                        else:
                            require(_typed(self.rows[q][1]) == _typed(val), "occupied")
        if fmt == adapter.CHAIN and op in ("state", "correct", "expectation"):
            payload = kwargs.get("values") if op == "correct" else body
            for v in (payload or {}).values():
                if isinstance(v, dict) and "@carry" in v:
                    self.carries = True
                    self.projects.add(v["@carry"]["scope"]["id"])
        command = pack((args, kwargs))
        receipt = dict(
            op=op, at=at, call=command, prior=self.head, wire=raw is not UNSET
        )
        if current:
            receipt["profile"] = RECORD_PROFILE
        if raw is not UNSET and (stored is None or "origin_format" in stored[2]):
            receipt["origin_format"] = fmt
        if op == "direct":
            receipt["frozen"] = pack(event.data)
            receipt["comparison"] = "literal-typed-v1"
        self.seq += 1
        self.head = digest((self.head, self.seq, ref, fmt, body, receipt))
        receipt["hash"] = self.head
        if stored is not None:
            require(digest(stored) == digest((fmt, body, receipt, self.seq)))
        self.add(ref, fmt, body, receipt, self.seq)
        return result

    def add(self, ref, fmt, body, receipt, seq):
        require(ref not in self.rows, "occupied")
        self.rows[ref] = (fmt, body, receipt, seq)
        self.pending.append(
            (
                *ref,
                fmt,
                to_json_text(body),
                seq,
                to_json_text(receipt) if receipt else None,
            )
        )

    def histories(self, project, method="queue"):
        return {
            "direct": self.design.history(project),
            "chains": chain_history.periods(self.design, project, method=method)
            if self.carries
            else (),
        }

    def replay(self, ref, record, *, verify=True):
        """Reproduce one admission using the profile bound into its receipt."""
        _, body, receipt, _ = record
        args, kwargs = unpack(receipt["call"])
        require(ref == args[0])
        stored = record if verify else None
        if receipt["wire"]:
            from .native_wire import insert

            # Pre-draft wire receipts inferred 0.3.0 from spelling alone.
            # They cannot establish affirmative activation on import.
            fmt = receipt.get("origin_format", adapter.NATIVE)
            require(fmt == record[0])
            insert(
                self,
                dict(ref._asdict(), values=body),
                receipt["at"],
                receipt["op"] == "expectation",
                origin_format=fmt,
                _stored=stored,
            )
        else:
            self.apply(receipt["op"], args, kwargs, stored=stored)

    def reviewed_differences(self, ref, *, cutoff_tick=None):
        """Compare the reviewed option and base with the original admission (§13.3)."""
        event = self.design.exact(ref)
        require(event.op == "direct", "invalid_target")
        _, body, _, stop = self.rows[ref]
        frame = body["@frame"]
        cutoff = frame["cutoff"]
        if type(cutoff) is int:
            require(
                cutoff_tick is None
                or type(cutoff_tick) is int
                and cutoff_tick == cutoff,
                "invalid_frame",
            )
            cutoff_tick = cutoff
        else:
            from .instants import parse_instant

            require(parse_instant(cutoff) is not None, "invalid_frame")
            require(type(cutoff_tick) is int, "cutoff_tick_required")

        # Reconstruct the evidence available when the directive was inserted.
        # A later backfill belongs to drift, even if it predates both cutoffs.
        prefix = Account()
        for q, record in self.rows.items():
            if record[3] is not None and record[3] < stop:
                prefix.replay(q, record)
        d = prefix.design
        line = frame["design"]["option"]
        if isinstance(line, dict):
            line = line["id"]
        reviewed = d.read(cutoff_tick, "option", project=ref.item, option=line)
        origins = {s for group in reviewed.values() for p in group for s in p.origins}
        required = {s for n in event.data.needs for s in n.proposed.origins}
        earlier, admitted = d.read(cutoff_tick), d.read(event.at)
        changed = {}
        for need in event.data.needs:
            key = need.field
            before, after = earlier.get(key, ()), admitted.get(key, ())
            if digest(before) != digest(after):
                changed[key] = (before, after)
        return dict(
            frame=deepcopy(frame),
            cutoff_tick=cutoff_tick,
            admitted_at=event.at,
            missing_origins=tuple(sorted(required - origins, key=repr)),
            changed_base=changed,
        )


def _rows(conn, targets=None):
    columns = """item_id,context_id,source_id,option_id,origin_format,
                 "values"::text AS body,receipt::text AS command,admission,dep_keys,isolated"""
    if targets is None:
        rows = conn.execute(
            f"SELECT {columns} FROM assertions ORDER BY admission NULLS LAST"
        )
    else:
        # Disjoint branches keep both GIN and the partial B-tree usable even
        # with very large numbers of isolated observations. The table lock is
        # held throughout this transaction. Only the latest history is needed.
        rows = conn.execute(
            f"""
          SELECT {columns} FROM assertions WHERE admission IS NOT NULL AND NOT isolated
          UNION ALL
          SELECT {columns} FROM assertions WHERE admission IS NOT NULL AND isolated AND dep_keys && %s::text[]
          UNION ALL
          SELECT {columns} FROM assertions WHERE admission IS NULL AND source_id<>'@attedra/history'
          UNION ALL
          SELECT latest.* FROM items i CROSS JOIN LATERAL (
            SELECT {columns} FROM assertions WHERE source_id='@attedra/history' AND item_id=i.id
            AND option_id IS NULL ORDER BY (("values"->>'revision')::bigint) DESC LIMIT 1
          ) AS latest WHERE i.period_cache IS NOT NULL
          ORDER BY admission NULLS LAST
        """,
            (["item:" + v for v in targets],),
        )
    for row in rows:
        yield (
            Quad(*row[:4]),
            (
                row[4],
                parse_json_text(row[5]),
                parse_json_text(row[6]) if row[6] else None,
                row[7],
            ),
            (row[8], row[9]),
        )


def _load(conn, *, omit=None, targets=None):
    a = Account()
    expected = {}
    for ref, record, meta in _rows(conn, targets):
        fmt, body, receipt, seq = record
        if receipt:
            a.stored_index[ref] = meta
            if targets is not None and seq != a.seq + 1:
                # A sparse append verifies each included admission. The audit
                # always reads the full prefix and verifies every intervening hash.
                a.seq, a.head = seq - 1, receipt["prior"]
        if ref == omit:
            continue
        if receipt:
            a.replay(ref, record, verify=omit is None)
        elif ref.context.startswith(PREFIX + "expect/"):
            expected[ref] = record
        elif fmt == "0.1.0":
            raise WriteError("legacy_snapshot_requires_legacy_reader")
        else:
            require(ref.source == PREFIX + "history" and ref.context.startswith(PREFIX))
            a.rows[ref] = record
    # A compatibility snapshot can contain only Items and Connections. Without
    # any assertions its immutable origin is still visible on the Item rows.
    if (
        not a.rows
        and conn.execute(
            "SELECT 1 FROM items WHERE origin_format='0.1.0' LIMIT 1"
        ).fetchone()
    ):
        raise WriteError("legacy_snapshot_requires_legacy_reader")
    if omit is None:
        require(
            digest(
                {
                    r: v
                    for r, v in a.rows.items()
                    if r.context.startswith(PREFIX + "expect/")
                }
            )
            == digest(expected)
        )
    a.pending.clear()
    a.metrics["loaded_admissions"] = len(a.stored_index)
    return a


def _writer_account(conn, incremental, proposed):
    indexed = incremental and not dependencies.missing(conn)
    caches = dependencies.caches(conn) if indexed else {}
    targets = (
        dependencies.indexed_append(conn, *proposed) if caches and proposed else None
    )
    tip = conn.execute("""SELECT admission,receipt->>'hash' FROM assertions
                        WHERE admission IS NOT NULL ORDER BY admission DESC LIMIT 1""").fetchone()
    if not tip or any(
        not maintenance.valid(cache, tip[1], project)
        for project, cache in caches.items()
    ):
        caches = {}
        targets = None
    a = _load(conn, targets=targets)
    if targets is not None:
        if a.projects != set(caches):
            a = _load(conn)
            targets = None
        else:
            a.seq, a.head = tip
            a.clean_append = True
            # A capture changes the overlay on other items of the decision.
            a.may_change_control = any(
                e.op in ("direct", "support", "correct", "withdraw")
                for e in a.design._events.values()
            )
    if tip:
        require((a.seq, a.head) == tip)
    a.incremental = incremental
    a.checkpoints = caches
    a.metrics.update(
        mode="incremental" if incremental else "full",
        previous_admissions=a.seq,
        isolated_skipped=a.seq - len(a.stored_index),
    )
    return a


def _latest(a, project):
    return max(
        (
            (body["revision"], body)
            for q, (_, body, _, _) in a.rows.items()
            if q.item == project and q.source == PREFIX + "history"
        ),
        default=(0, None),
        key=lambda x: x[0],
    )[1]


def _maintain(a):
    histories = maintenance.evaluate(a)
    for p in sorted(a.projects):
        prev = _latest(a, p)
        history = histories[p]
        value = pack(history)
        if (prev and digest(prev["periods"]) == digest(value)) or (
            not prev and not any(history.values())
        ):
            continue
        revision = (prev["revision"] if prev else 0) + 1
        body = {
            "revision": revision,
            "periods": value,
            "snapshot": a.head,
            "previous": digest(prev),
        }
        ref = Quad(p, PREFIX + str(revision), PREFIX + "history", None)
        a.add(ref, "0.3.0" if history["chains"] else "0.2.0", body, None, None)


def _flush(conn, a):
    if not a.pending:
        return
    ids = a.identities(Quad(*r[:4]) for r in a.pending)
    _maintain(a)
    pairs = set()
    for row in a.pending:
        q = Quad(*row[:4])
        ids.update(filter(None, q))
        if q in a.design._events and a.design._events[q].op == "connection":
            pair = a.design._events[q].data[:2]
            pairs.add(pair)
            ids.update(pair)
    conn.execute(
        """INSERT INTO items(id,kind,origin_format)
                    SELECT unnest(%s::text[]),'identity','0.2.0' ON CONFLICT DO NOTHING""",
        (sorted(ids),),
    )
    with conn.cursor() as cur:
        if pairs:
            cur.executemany(
                """INSERT INTO connections(from_id,to_id,properties,origin_format)
                                VALUES (%s,%s,'{}','0.2.0') ON CONFLICT DO NOTHING""",
                sorted(pairs),
            )
        cur.executemany(
            f"""INSERT INTO assertions ({COLUMNS})
                            VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s::jsonb)""",
            a.pending,
        )
    maintenance.persist(conn, a)
    a.pending.clear()


class NativeSession:
    """Typed quad API. A detached snapshot is safe to use after leaving a transaction."""

    def __init__(self, conn, *, incremental=True):
        self.conn = conn
        self.incremental = incremental
        self.last_maintenance = {}
        self._active = None
        self._removal_plans = {}

    def batch(self):
        return self._transaction(None)

    @contextmanager
    def _transaction(self, proposed):
        require(self._active is None, "nested_batch")
        with self.conn.transaction():
            require(
                self.conn.execute("SHOW transaction_isolation").fetchone()[0]
                == "read committed",
                "isolation_not_supported",
            )
            self.conn.execute("LOCK TABLE assertions IN SHARE ROW EXCLUSIVE MODE")
            self.last_maintenance = {}
            self._active = _writer_account(self.conn, self.incremental, proposed)
            try:
                yield self
                require(not self._active.failed, "batch_aborted")
                _flush(self.conn, self._active)
                metrics = self._active.metrics
            finally:
                self._active = None
        self.last_maintenance = metrics

    def dependencies(self, **query):
        """Find committed historical dependencies under the current transaction."""
        require(self._active is None, "pending_writes")
        with self.conn.transaction():
            self.conn.execute("LOCK TABLE assertions IN SHARE MODE")
            require(not dependencies.missing(self.conn), "index_unavailable")
            return dependencies.lookup(self.conn, **query)

    def rebuild_indexes(self):
        """Rebuild acceleration metadata from authority with no new Assertion."""
        require(self._active is None, "pending_writes")
        with self.conn.transaction():
            self.conn.execute("LOCK TABLE assertions IN SHARE ROW EXCLUSIVE MODE")
            a = _load(self.conn)
            maintenance.reindex(self.conn, a)
            require(not any(self.audit().values()), "admission_unverified")
            return deepcopy(a.metrics)

    def _account(self):
        if self._active is not None:
            return self._active
        with self.conn.transaction():
            return _load(self.conn)

    def work(self, at, mode, project, option=None):
        """Use the committed current frame when possible, replay all other cuts."""
        if self._active is None and self.incremental and type(at) is int and (
            option is None or isinstance(option, str) and option
        ):
            Design.work_address(project, mode, option)
            with self.conn.transaction():
                result = maintenance.current_work(
                    self.conn, at, project, Design._address(project, mode, option)
                )
            if result is not None:
                return result
        return self._account().public_design().work(at, mode, project, option)

    def snapshot(self):
        return deepcopy(self._account().public_design())

    def _mutate(self, op, *args, **kwargs):
        if self._active is None:
            with self._transaction((op, args, kwargs)):
                return self._mutate(op, *args, **kwargs)
        try:
            if len(args) < 2 or op in ("support", "release"):
                import inspect

                bound = inspect.signature(getattr(self._active.design, op)).bind(
                    *args, **kwargs
                )
                if op in ("support", "release"):
                    unit = bound.arguments["expectation"]
                    bound.arguments["expectation"] = self._active.resolved_units.get(
                        unit, unit
                    )
                args, kwargs = bound.args, bound.kwargs
            return self._active.apply(op, deepcopy(args), deepcopy(kwargs))
        except Exception:
            self._active.failed = True
            raise

    def __getattr__(self, name):
        if name in MUTATIONS:
            return partial(self._mutate, name)
        if name in READS:

            def read(*args, **kwargs):
                account = self._account()
                # Stored histories use the model's stable unit encoding.
                design = (
                    account.public_design()
                    if name
                    in (
                        "adoption",
                        "outstanding",
                        "exact",
                        "requirement_conflicts",
                        "participant",
                        "governing",
                        "masked",
                    )
                    else account.design
                )
                return getattr(design, name)(*args, **kwargs)

            return read
        raise AttributeError(name)

    def record(self, ref):
        adapter.quad(ref._asdict())
        if self._active is None:
            # NULLS NOT DISTINCT protects base uniqueness. A concrete IS NULL
            # predicate also lets the planner use the complete unique key.
            if ref.option is None:
                predicate, params = "option_id IS NULL", tuple(ref[:3])
            else:
                predicate, params = "option_id=%s", tuple(ref)
            with self.conn.transaction():
                dbrow = self.conn.execute(
                    """SELECT origin_format,"values"::text FROM assertions
                    WHERE item_id=%s AND context_id=%s AND source_id=%s AND """
                    + predicate,
                    params,
                ).fetchone()
                require(dbrow is not None, "not_found")
                return dict(
                    ref._asdict(),
                    origin_format=dbrow[0],
                    values=parse_json_text(dbrow[1]),
                )
        row = self._active.rows.get(ref)
        require(row is not None, "not_found")
        return dict(ref._asdict(), origin_format=row[0], values=deepcopy(row[1]))

    def reviewed_basis(self, ref):
        """Full document and selector basis, separate from frozen sub-option elements."""
        payload = self.record(ref)["values"]
        require(
            (payload or {}).get("@action") == "direct_option"
            or (payload or {}).get("@action") == "review" and "@x-detection" in payload,
            "invalid_target",
        )
        return payload["@basis"]

    def reviewed_differences(self, ref, *, cutoff_tick=None):
        """Read the admission-time differences. Map timestamp cutoffs to host ticks."""
        return self._account().reviewed_differences(ref, cutoff_tick=cutoff_tick)

    def chain_report(self, project, at, mode="base", **kwargs):
        return chain_history.report(self._account().design, project, at, mode, **kwargs)

    def chain_history(self, project, **kwargs):
        return chain_history.periods(self._account().design, project, **kwargs)

    def recorded_history(self, project):
        if self._active is not None:
            last = _latest(self._active, project)
        else:
            with self.conn.transaction():
                row = self.conn.execute(
                    """SELECT "values"::text FROM assertions
                    WHERE item_id=%s AND source_id='@attedra/history' AND option_id IS NULL
                    ORDER BY (("values"->>'revision')::bigint) DESC LIMIT 1""",
                    (project,),
                ).fetchone()
                last = parse_json_text(row[0]) if row else None
        return unpack(last["periods"]) if last else {"direct": (), "chains": ()}

    def audit(self):
        # Hold one snapshot across the independently read index metadata and
        # authority. The write path already holds a conflicting table lock.
        if self._active is not None:
            require(not self._active.pending, "pending_writes")
            return self._audit(self._active)
        with self.conn.transaction():
            self.conn.execute("LOCK TABLE assertions IN SHARE MODE")
            return self._audit(_load(self.conn))

    def _audit(self, a):
        errors = []
        # A valid transport digest can cover an incomplete source inventory.
        # Require every interned Item and exactly the pairs established by acts.
        items = {r[0] for r in self.conn.execute("SELECT id FROM items")}
        pairs = set(self.conn.execute("SELECT from_id,to_id FROM connections"))
        if pairs != a.pairs:
            errors.append(("connections", "inventory"))
        if not a.identities(a.rows) <= items:
            errors.append(("items", "inventory"))
        indexed, isolated, _, _ = dependencies.describe(a)
        for ref, keys in indexed.items():
            if a.stored_index.get(ref) != (keys, ref in isolated):
                errors.append(("dependencies", ref))
        caches = dependencies.caches(self.conn)
        for project, cache in caches.items():
            if project not in a.projects or not maintenance.valid(
                cache, a.head, project
            ):
                errors.append((project, "checkpoint"))

        admissions = {
            receipt["hash"]: seq for _, _, receipt, seq in a.rows.values() if receipt
        }
        for p in sorted(
            a.projects | {q.item for q in a.rows if q.source == PREFIX + "history"}
        ):
            prior = None
            previous_seq = 0
            records = sorted(
                (
                    v[1]
                    for q, v in a.rows.items()
                    if q.item == p and q.source == PREFIX + "history"
                ),
                key=lambda b: b["revision"],
            )
            for index, b in enumerate(records, 1):
                seq = admissions.get(b.get("snapshot"), 0)
                ref = Quad(p, PREFIX + str(index), PREFIX + "history", None)
                if (
                    seq <= previous_seq
                    or ref not in a.rows
                    or digest(a.rows[ref][1]) != digest(b)
                ):
                    errors.append((p, "snapshot", index))
                previous_seq = seq
                if b["previous"] != digest(prior) or b["revision"] != index:
                    errors.append((p, "revision", index))
                prior = b
            actual = prior["periods"] if prior else pack({"direct": (), "chains": ()})
            if p in caches and maintenance.valid(caches[p], a.head, p):
                cached = maintenance.account_at_head(caches[p])
                if digest(actual) != digest(pack(cached)):
                    errors.append((p, "checkpoint_state"))
                work = caches[p].get("work")
                if work is not None:
                    view = a.public_design()
                    view._materialize(p)
                    frames = view._snapshots[p]
                    tick = max(frames, default=None)
                    if tick is None or work != [tick, pack(frames[tick])]:
                        errors.append((p, "checkpoint_work"))
            if digest(actual) != digest(pack(a.histories(p, method="sql"))):
                errors.append((p, "periods"))
        return {"differences": errors, "unverified": []}

    def insert(self, record, *, at, expectation=False, origin_format=None):
        """Insert a §13 record under host-resolved effective and context semantics."""
        from .native_wire import insert

        if self._active is None:
            with self.batch():
                return self.insert(record, at=at, expectation=expectation, origin_format=origin_format)
        try:
            return insert(self._active, record, at, expectation, origin_format=origin_format)
        except Exception:
            self._active.failed = True
            raise

    def plan_removal(self, ref):
        """Conservative physical deletion for a single unreferenced tail state.

        Recompute even for uncited suppressors. A directive's retained full prefix
        is an admission dependency. Non-tail deletions would break the hash chain.
        """
        if self._active is None:
            with self.batch():
                return self.plan_removal(ref)
        details = self._removal_details(ref)
        if not details["reasons"]:
            token = token_hex(16)
            self._removal_plans[token] = (digest(details), self._tail_version())
            details["plan"] = token
        return details

    def _tail_version(self):
        # An identical re-creation can have the same admission digest. Bind
        # permission to this database row too, without retaining tombstones.
        return self.conn.execute(
            "SELECT tableoid::text, xmin::text, ctid::text FROM assertions WHERE admission=%s",
            (self._active.seq,),
        ).fetchone()

    def _removal_details(self, ref):
        a = self._active
        require(not a.pending, "pending_writes")
        require(ref in a.rows, "not_found")
        record = a.rows[ref]
        reasons = []
        impacted = []
        if not record[2] or record[2]["op"] != "state":
            reasons.append("protected_record")
        else:
            # A batch's last admission may anchor a period revision even if its
            # own value was unrelated to the work that caused that revision.
            if record[3] != a.seq or any(
                q.source == PREFIX + "history" and body["snapshot"] == a.head
                for q, (_, body, _, _) in a.rows.items()
            ):
                reasons.append("admission_dependency")
            for q, (_, body, _, _) in a.rows.items():
                if q != ref and any(
                    r.get("@ref") == "assertion" and adapter.quad(r) == ref
                    for r in a.references(q)
                ):
                    reasons.append("referenced")
            try:
                other = _load(self.conn, omit=ref)
                for project in sorted(a.projects | other.projects):
                    before, after = a.histories(project), other.histories(project)
                    for kind in before:
                        if before[kind] != after[kind]:
                            impacted.append((project, kind))
                if impacted:
                    reasons.append("historical_work")
            except (WriteError, KeyError):
                reasons.append("dependent_record")
        return dict(
            ref=ref, head=a.head, reasons=sorted(set(reasons)), affected=impacted
        )

    def cancel_removal(self, plan):
        require(
            isinstance(plan, dict) and isinstance(plan.get("plan"), str), "plan_unknown"
        )
        require(self._removal_plans.pop(plan["plan"], None) is not None, "plan_unknown")
        return {"status": "cancelled"}

    def confirm_removal(self, plan):
        require(isinstance(plan, dict), "plan_unknown")
        if plan.get("reasons"):
            raise WriteError("removal_blocked")
        details = plan.copy()
        token = details.pop("plan", None)
        require(isinstance(token, str), "plan_unknown")
        expected = self._removal_plans.pop(token, None)
        require(expected is not None, "plan_unknown")
        with self.batch():
            a = self._active
            require(expected == (digest(details), self._tail_version()), "plan_stale")
            require(a.head == details.get("head"), "plan_stale")
            current = self._removal_details(details["ref"])
            require(current == details, "plan_stale")
            require(not current["reasons"], "removal_blocked")
            self.conn.execute("DELETE FROM assertions WHERE admission=%s", (a.seq,))
            NativeSession(self.conn).rebuild_indexes()
