"""Native record input, after the host resolves context kind and effective tick."""

from . import adapter
from .chains import validate_values
from .design import Field, Selector, _typed, contains_carry
from .errors import WriteError
from .instants import parse_instant
from .values import iter_refs, normalize


def check(valid, code="invalid_control"):
    if not valid:
        raise WriteError(code)


def ident(r):
    check(isinstance(r, dict) and r.get("@ref") == "item" and r.get("id"))
    return r["id"]


def selector(r):
    check(isinstance(r, dict) and r.get("@ref") == "assertion")
    return Selector(adapter.quad(r), r.get("property"))


def unique(values, fn):
    check(isinstance(values, list))
    result = tuple(map(fn, values))
    check(len(result) == len(set(result)), "duplicate_member")
    return result


def sources(value):
    refs = unique(value, selector) if isinstance(value, list) else (selector(value),)
    check(refs, "invalid_basis")
    return frozenset(refs)


def withdrawal_target(design, field, at):
    """An option can withdraw a local carrier. Issuance owes the base carrier."""
    positions = design._local(None, at).get(field, ())
    check(len(positions) == 1 and positions[0].state == "stated", "invalid_target")
    origins = positions[0].origins
    check(len(origins) == 1, "ambiguous_difference")
    target = next(iter(origins))
    check(target.ref.option is None and target.prop == field.prop, "invalid_target")
    return target


def required_act(design, field, position, at, act):
    # Accept the earlier development spelling when replaying its records, too.
    legacy = "@action" in act
    key = "@action" if legacy else "kind"
    target = "connection" if field.edge else "target"
    if legacy:
        target = "@" + target
    check(set(act) in ({key, target}, {key, target, "by"}))
    issuer = ident(act["by"]) if "by" in act else None
    if field.edge:
        check(
            act[key] == ("connect" if position.value else "disconnect")
            and act[target]
            == {"@ref": "connection", "from": field.item, "to": field.source}
        )
    else:
        check(act[key] == "withdraw" and (issuer is None or issuer == field.source))
        check(selector(act[target]) == withdrawal_target(design, field, at))


def directive(a, q, at, body):
    d = a.design
    check(ident(body["@project"]) == q.item, "wrong_project")
    line = ident(body["@option"])
    declaration = d._line(line, at)
    frame = body["@frame"]
    view = frame["design"]
    check(
        view.get("mode") == "option" and frame.get("perspective") == "record",
        "invalid_frame",
    )
    for key, expected in (
        ("project", q.item),
        ("option", declaration["source"] or line),
    ):
        value = view[key]
        check(
            (ident(value) if isinstance(value, dict) else value) == expected,
            "wrong_frame",
        )
    check(
        ident(frame["scope"]) == q.item
        and frame.get("interpretation") is None
        and frame.get("interpretation_version") is None
        and "cutoff" in frame,
        "invalid_frame",
    )
    check(isinstance(body["@basis"], list) and isinstance(body["@requires"], list))
    basis = set(
        unique([r for r in body["@basis"] if r.get("@ref") == "assertion"], selector)
    )
    by = {}
    binding_origins = {}
    for binding in body.get("@bindings", []):
        source = selector(binding["from"])
        f = Field(source.ref.item, source.ref.source, source.prop)
        check(source in basis and "support" not in binding["from"], "invalid_binding")
        check(f not in by, "duplicate_binding")
        binding_origins[f] = source
        by[f] = ident(binding["by"])
    changes = d._difference(
        line, at, by, admission=True, binding_origins=binding_origins
    )
    targets = unique(body["@targets"], selector)
    check(all(t.ref.option is None for t in targets))
    remaining = set(changes)
    used = set()
    expectations = {}
    for requirement in body["@requires"]:
        origins = sources(requirement["from"])
        check(origins <= basis, "invalid_basis")
        candidates = [f for f in remaining if origins == changes[f].origins]
        check(len(candidates) == 1, "incomplete_directive")
        f = candidates[0]
        p = changes[f]
        remaining.remove(f)
        if f.edge or p.state == "withdrawn":
            check(set(requirement) == {"from", "act"})
            required_act(d, f, p, at, requirement["act"])
        else:
            check(set(requirement) == {"from", "expectation"})
            t = selector(requirement["expectation"])
            check(
                t.ref.option is None
                and (t.ref.item, t.ref.source, t.prop) == (f.item, f.source, f.prop)
            )
            rec = a.rows.get(t.ref)
            if rec and rec[2] and rec[2]["op"] == "expectation":
                admitted_at = rec[2]["at"]
            else:
                # Only a genuine generated selector from a verified directive
                # can stand in for an explicitly submitted expectation.
                internal = a.resolved_units.get(t)
                check(
                    rec and a.published_units.get(internal) == t,
                    "unresolved_expectation",
                )
                # O51 permits independent project supports of the same duty.
                # Design.direct checks the adopting line's project and liveness.
                admitted_at = d._account[internal.ref].at
            check(
                admitted_at <= at
                and (
                    rec[1] is None
                    if f.prop is None
                    else rec[1] is not None
                    and f.prop in rec[1]
                    and _typed(rec[1][f.prop]) == _typed(p.value)
                ),
                "incomplete_directive",
            )
            if contains_carry(p.value):
                check((rec[0] == adapter.CHAIN) == bool(p.origins - p.inert_origins),
                      "incomplete_directive")
            used.add(t)
            expectations[f] = t
    check(
        not remaining and {t.ref for t in used} == {t.ref for t in targets},
        "incomplete_directive",
    )
    partial = set()
    for ref in {t.ref for t in targets}:
        value = a.rows[ref][1]
        whole = {None} if value is None else set(value)
        listed = {t.prop for t in targets if t.ref == ref}
        required = {s.prop for s in used if s.ref == ref}
        check(
            required == (whole if listed == {None} else listed), "incomplete_directive"
        )
        if required != whole:
            partial.update(Selector(ref, p) for p in required)
    if partial:
        # A new expectation must account for the entire row. Only reuse
        # can select a subset. Design.direct also checks each unit is live.
        bound = {s for units in d._bound_units.values() for s in units.values()}
        check(partial <= bound, "incomplete_directive")
    return "direct", (line,), dict(by=by, requires=changes, expectations=expectations)


def members(body):
    """Keep original order in receipts while giving selection IDs set semantics."""
    values = body["@members"]
    check(isinstance(values, list))
    return tuple(dict.fromkeys(map(ident, values)))


def replay_value(body):
    if (body or {}).get("@action") == "register_selection":
        check("@members" in body)
        body = {**body, "@members": sorted(members(body))}
    return _typed(body)


def translate(a, q, at, body, expectation, *, origin_format=adapter.NATIVE):
    action = (body or {}).get("@action")
    if not action:
        if origin_format == adapter.CHAIN:
            validate_values(body)
        if expectation:
            check(
                q.option is None
                and (body is None or body and not any(k.startswith("@") for k in body))
            )
            return "expectation", (), {}
        return "state", (body,), {}
    lifecycle = action in ("connect", "disconnect", "reconnect")
    check(not expectation and (q.option is None or lifecycle))
    if action == "declare_set":
        ident(body["@project"])
        check(
            not any(
                r.item == q.item and v[2] and v[2]["op"] == "declare_set"
                for r, v in a.rows.items()
            ),
            "occupied",
        )
        return action, (), {}
    if action == "declare_option":
        group = ident(body["@set"])
        sets = [
            v
            for r, v in a.rows.items()
            if r.item == group and v[2] and v[2]["op"] == "declare_set"
        ]
        check(len(sets) == 1 and sets[0][2]["at"] <= at, "unknown_set")
        return (
            "declare",
            (ident(sets[0][1]["@project"]), group, unique(body["@parents"], ident)),
            {},
        )
    if action == "declare_combination":
        return (
            "declare",
            (ident(body["@project"]), None, unique(body["@parents"], ident)),
            {"combination": True},
        )
    if action == "declare_sub_option":
        return (
            "declare",
            (ident(body["@project"]),),
            dict(
                source=ident(body["@from_option"]),
                takes=unique(body["@takes"], selector),
            ),
        )
    if action == "consider":
        return action, (unique(body["@takes"], selector),), {}
    if action == "register_selection":
        return (
            "register",
            (ident(body["@project"]), members(body)),
            {},
        )
    if lifecycle:
        if action == "connect" or (action == "disconnect" and "@connection" in body):
            # Keep the earlier development spelling of a disconnect readable.
            check("@targets" not in body)
            c = body["@connection"]
        else:
            check("@connection" not in body)
            targets = body["@targets"]
            check(isinstance(targets, list) and len(targets) == 1)
            c = targets[0]
        check(c["@ref"] == "connection")
        if action == "reconnect":
            after = selector(body["@after"]).ref if "@after" in body else None
            prior = a.design._connection_state(q, at, c["from"], c["to"], after)
            check(prior is False, "invalid_connection")
        return "connection", (c["from"], c["to"], action != "disconnect"), {}
    if action == "direct_option":
        return directive(a, q, at, body)
    if action == "retire_option":
        d = a.design
        required = d._selectors(q.item, at) if d._line(q.item, at)["source"] else set()
        check(
            set(required)
            <= {selector(r) for r in body["@basis"] if r.get("@ref") == "assertion"}
        )
        return "retire", (), {}
    raise WriteError("unsupported_control")


def _check_control(body):
    """Extra checks on new admissions. Old receipts retain their original bytes."""
    action = (body or {}).get("@action")
    if action == "declare_set" and "@steward" in body:
        ident(body["@steward"])
    if action == "direct_option":
        # The host resolves contextual cutoffs (e.g. milestones) into ticks.
        # A fixed timestamp is also supported by the §13.9 example.
        cutoff = body["@frame"]["cutoff"]
        check(type(cutoff) is int or parse_instant(cutoff) is not None, "invalid_frame")
    if action:
        for ref in iter_refs(body.get("@basis", [])):
            if ref["@ref"] == "artifact":
                check(
                    ref["id"].strip()
                    and isinstance(ref.get("edition"), str)
                    and ref["edition"].strip(),
                    "invalid_basis",
                )


def insert(a, record, at, expectation=False, *, origin_format=None, _stored=None):
    check(type(at) is int and type(expectation) is bool, "invalid_event")
    row = adapter.from_native(record, origin_format=origin_format)
    fmt = row["origin_format"]
    q = adapter.quad(row)
    body = normalize(row["values"])
    previous = a.rows.get(q)
    if previous:
        check(previous[0] == fmt, "format_mismatch")
        check(
            previous[2]
            and previous[2].get("wire")
            and previous[2]["at"] == at
            and (previous[2]["op"] == "expectation") == expectation
            and replay_value(previous[1]) == replay_value(body),
            "occupied",
        )
        return q
    for r in iter_refs(body):
        if r["@ref"] == "assertion":
            a.validate_selector(r)
    try:
        if _stored is None or "profile" in _stored[2]:
            _check_control(body)
        op, args, kwargs = translate(a, q, at, body, expectation, origin_format=fmt)
        if "@after" in (body or {}):
            check(op in ("state", "connection", "direct"))
            after = selector(body["@after"])
            check(
                after.prop is None and "support" not in body["@after"],
                "invalid_control",
            )
            kwargs["after"] = after.ref
            if op == "state":
                # The receipt keeps the original payload. Only the domain values
                # belong in the Design event, where order has its own field.
                args = ({k: v for k, v in body.items() if k != "@after"},)
        return a.apply(op, (q, at, *args), kwargs, raw=body, stored=_stored, origin_format=fmt)
    except (KeyError, TypeError, AttributeError, IndexError) as exc:
        raise WriteError("invalid_control") from exc
