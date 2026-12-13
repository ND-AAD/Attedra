"""Event-time chain accounts. One period per addressed family, never per path."""

from collections import defaultdict
from copy import deepcopy

from .chains import ChainEngine, _identity, _key, _source_roles, _test_pair, as_ref, compare_chains
from .design import Design, Field
from .errors import WriteError
from .values import iter_refs
from .adapter import quad
from .native_codec import digest


def report(
    design,
    project,
    at,
    mode="base",
    *,
    option=None,
    members=(),
    property=None,
    items=None,
    participant=None,
    method="queue",
    interpretation=None,
    version=None,
):
    result, _ = _evaluate(
        design, project, at, mode, option=option, members=members, property=property,
        items=items, participant=participant, method=method, interpretation=interpretation,
        version=version,
    )
    return result


def _evaluate(
    design, project, at, mode="base", *, option=None, members=(), property=None,
    items=None, participant=None, method="queue", interpretation=None, version=None,
    surviving=None,
):
    """Keep the comparison and its replacement evidence in the same resolved view."""
    frame = dict(
        scope=project,
        cutoff=at,
        perspective=participant or "record",
        design=dict(mode=mode, project=project, option=option, members=sorted(members)),
        interpretation=interpretation,
        interpretation_version=version,
    )
    kwargs = dict(
        project=project, option=option, members=frame["design"]["members"], mode=mode
    )
    if participant is not None:
        visible = design.participant(at, participant, **kwargs)
        rows = visible["positions"]
    else:
        rows = design.read(at, **kwargs)
    order = design.chain_order(at, visible["excluded"] if participant is not None else ())
    engine = ChainEngine(rows, frame=frame, method=method, **order)
    return engine._report(property, items, surviving=surviving), rows


def _uncertain(result, family):
    rows = [
        v
        for v in result["limitations"] + result["ambiguous"]
        if v.get("item") in (None, family[0])
        and v.get("property") in (None, family[1])
        and (not v.get("family") or tuple(v["family"]) == family)
    ]
    if len(rows) > 1:
        rows.sort(key=_key)
    return rows


def _causes(events):
    labels = {
        "declare": "declaration",
        "direct": "directive",
        "consider": "consideration",
        "retire": "retirement",
        "withdraw": "withdrawal",
        "cancel": "withdrawal",
    }
    causes = {labels[e.op] for e in events if e.op in labels}
    return next(iter(causes)) if len(causes) == 1 else "evidence"


def _families(result):
    out = defaultdict(list)
    for row in result["findings"]:
        out[tuple(row["family"])].append(row)
    # One candidate arrives in traversal order. Several candidates are merged
    # by identity. A tie outside this family must not change its recorded proof.
    for rows in out.values():
        if len(rows) > 1:
            rows.sort(key=_identity)
    return out


def _equivalent(left, right):
    """A changed path is trace evidence. Only changed endpoints own new work."""

    def material(row):
        return digest(
            (
                row["kind"],
                row["comparison"],
                row.get("headers"),
                row.get("alternatives"),
                [
                    (s["ground"], s["role"], s["value"], s["origins"])
                    for s in row["sides"]
                ],
            )
        )

    return bool(left and right) and sorted(map(material, left)) == sorted(
        map(material, right)
    )


def _detection_basis(design, rows):
    """Compare meaning and routes, leaving the recorded proof byte-for-byte intact."""

    def origins(refs):
        # An ordinary reissue can move to another context. Keep the exact
        # identity of a correction, directive or structural witness.
        return [
            {k: v for k, v in r.items() if k != "context"}
            if r.get("property") and quad(r) not in design._corrections
            else r
            for r in refs
        ]

    def basis(row):
        return (
            row["family"],
            row["kind"],
            row["comparison"],
            row["proof"],
            [
                (s["ground"], s["role"], s["value"], origins(s["origins"]))
                for s in row["sides"]
            ],
            origins(row.get("headers", ())),
            [
                (
                    origins(h["link_origins"]),
                    origins(h["rule_origins"]),
                    h["scope"],
                    h["receiver"],
                    h["pair"],
                    h.get("membership_graph", h["membership"]),
                )
                for h in row["support"]
            ],
            [basis(v) for v in row.get("alternatives", ())],
        )

    return _key([basis(row) for row in rows])


def _ending(result, family, prior, relevant, previous):
    endpoints = {
        (quad(r), r.get("property"))
        for row in prior
        for side in row["sides"]
        for r in side["origins"]
    }
    if any(e.op == "withdraw" and e.data in endpoints for e in relevant):
        return "withdrawal"
    passing = [
        r
        for r in result["comparisons"]
        if tuple(r["family"]) == family and r["kind"] == "match"
    ]
    tests = {_test_pair(r) for r in passing}
    for row in prior:
        if _test_pair(row) in tests:
            continue
        # §8.5 also permits a new compatible ground from the same source.
        # An unrelated pair that was already passing cannot explain an end.
        replacements = [r for r in passing if _source_roles(r) == _source_roles(row)]
        if not replacements:
            return "carry_ended"
        old = {_test_pair(r) for r in previous()["comparisons"] if r["kind"] == "match"}
        if all(_test_pair(r) in old for r in replacements):
            return "carry_ended"
    return "alignment"


def _departure(design, line, at, batch):
    """Return acts that can close this option, excluding unrelated issues."""
    lines = {line} | design._parents(line)
    lines.update(design._lines[n].data["source"] for n in tuple(lines))
    lines.discard(None)
    groups = {design._lines[n].data["group"] for n in lines} - {None}
    linked = {
        n
        for n, declaration in design._lines.items()
        if declaration.data["source"] in lines or declaration.data["group"] in groups
    }
    triggers = {
        e.ref
        for e in batch
        if e.op == "retire"
        and (e.ref.item in lines or design._lines[e.ref.item].data["source"] in lines)
    }
    for event in design._live(at):
        if not event.data.named.intersection(lines | linked):
            continue
        triggers.add(event.ref)
        for need in event.data.needs:
            triggers.update(s.ref for s in design._evidence(event, need, at)[1])
    # The issuance of the closing communication is evidence for that act.
    # A different source or context at the same tick is not.
    communications = {
        (e.ref.source, e.ref.context) for e in batch if e.ref in triggers
    }
    return [
        e for e in batch if e.ref in triggers
        or (e.op == "issue" and (e.ref.source, e.ref.context) in communications)
    ]


def _relevant(batch, address, proofs):
    # Include superseding records, even after an old link has left the new proof.
    selectors = [r for r in iter_refs(proofs) if r.get("@ref") == "assertion"]
    refs = {quad(r) for r in selectors}
    # The document that disconnects a pair need not have issued its membership.
    membership = {
        (edge["start"], edge["end"])
        for proof in proofs
        for hop in proof.get("support", ())
        for edge in hop.get("membership_graph", hop.get("membership", ()))
    }

    fields = {(r["item"], r["source"], r.get("property")) for r in selectors}
    carriers = {(quad(r), r.get("property")) for r in selectors}

    def relevant(e):
        if e.ref in refs:
            return True
        if e.op == "state":
            return any(
                (e.ref.item, e.ref.source) == (i, s)
                and (e.data is None or prop in e.data)
                for i, s, prop in fields
            )
        if e.op == "withdraw":
            return e.data in carriers
        if e.op == "connection":
            return e.data[:2] in membership
        if e.op in ("direct", "support"):
            return any(
                (n.field.item, n.field.source, n.field.prop) in fields
                or any(o.ref in refs for o in n.proposed.origins)
                for n in e.data.needs
            )
        if e.op in ("declare", "consider", "retire"):
            return e.ref.item == address[1]
        return e.op in ("cancel", "release") and address[0] != "base"

    return [e for e in batch if relevant(e)]


def periods(
    design: Design,
    project,
    *,
    mode=None,
    option=None,
    method="queue",
    interpretation=None,
    version=None,
):
    """Rebuild at corrected boundaries. A snapshot used for a preview never owns work.

    This development profile auto-detects carried disagreements. A direct disagreement
    at the same place contributes to that family. The direct account remains separately
    queryable. An unavailable comparison never settles an existing disagreement.
    """
    if mode:
        Design.work_address(project, mode, option)
    history = incremental(
        design,
        project,
        method=method,
        interpretation=interpretation,
        version=version,
    )
    if mode:
        address = Design._address(project, mode, option)
        return tuple(p for p in history if p["address"] == address)
    return history


def incremental(
    design: Design,
    project,
    *,
    start=None,
    seed=None,
    save=None,
    stop=None,
    method="queue",
    interpretation=None,
    version=None,
):
    """Replay corrected event ticks from an inclusive boundary.

    Supply the complete unfiltered history strictly before start for the same
    project, interpretation and visible account. For a backfill or correction,
    rewind to the earliest affected effective tick, including a removed tick.
    An empty seed is valid when no work predates start. Omit start and seed
    to rebuild everything.

    After every completed tick call save(tick, periods), then stop(tick, periods).
    Both observe a tuple of live dictionaries. Serialize or copy it immediately
    to retain a checkpoint and never mutate it. A true stop result returns the
    complete prefix through that tick. The input seed remains untouched.
    """
    events = defaultdict(list)
    for e in design._account.values():
        if start is None or e.at >= start:
            events[e.at].append(e)
    history = list(deepcopy(seed or ()))
    active, cleared = {}, {}
    # Open periods must point to the dictionaries in history. Their previous
    # findings, limitations and suppression evidence control the next transition.
    for period in history:
        if period["end"] is not None:
            continue
        key = period["address"], period["unit"]
        target = active if period["kind"] == "chain" else cleared
        target[key] = period
    for at, batch in sorted(events.items()):
        relevant = batch

        def change(label):
            return dict(
                at=at,
                cause=label,
                records=tuple(sorted((e.ref for e in relevant), key=repr)),
            )

        addresses = [("base", None), ("directed", project)]
        for line in sorted(design._lines, key=lambda k: (len(design._parents(k)), k)):
            declaration = design._lines[line]
            if (
                declaration.at <= at
                and declaration.data["project"] == project
                and not declaration.data["combination"]
            ):
                if design.standing(line, at) in ("open", "accepted"):
                    addresses.append(("option", line))
        for tracked in (active, cleared):
            for key in list(tracked):
                address, family = key
                if address not in addresses:
                    relevant = _departure(design, address[1], at, batch)
                    tracked.pop(key)["end"] = change(design.standing(address[1], at))
        views = {}
        for address in addresses:
            name, who = address
            result = report(
                design,
                project,
                at,
                name,
                option=who if name == "option" else None,
                method=method,
                interpretation=interpretation,
                version=version,
            )
            if any(
                value.get("limitation") in ("evaluation_limit", "inconsistent_order")
                for value in result["limitations"]
            ):
                raise WriteError("incomplete_maintenance")
            current = _families(result)
            views[address] = current
            if name == "option":
                inherited = [
                    views[("option", p)]
                    for p in sorted(design._parents(who))
                    if ("option", p) in views
                ]
                if not inherited:
                    inherited = [views["directed", project]]
                # A family already supplied by a parent keeps that work address.
                lower = {}
                for variant in inherited:
                    for fam, pairs in variant.items():
                        if fam not in lower or _equivalent(pairs, current.get(fam)):
                            lower[fam] = pairs
            else:
                lower = views.get(("base", None), {}) if name == "directed" else {}
            # A temporarily absent inherited finding matters even if the next
            # issued route is identical. Record the full interval of suppression.
            local = lower.keys() | {f for a, f in cleared if a == address}
            for family in sorted(local):
                key = address, family
                if _uncertain(result, family):
                    continue
                suppressed = (
                    family in lower
                    and family not in current
                    and any(f["support"] for f in lower[family])
                )
                relevant = _relevant(
                    batch,
                    address,
                    lower.get(family, [])
                    + current.get(family, [])
                    + cleared.get(key, {}).get("affected", []),
                )
                if suppressed and key not in cleared:
                    rows = design.read(
                        at,
                        name,
                        project=project,
                        option=who if name == "option" else None,
                    )
                    old = dict(
                        address=address,
                        kind="chain_clearing",
                        unit=family,
                        begin=change(_causes(relevant)),
                        affected=lower[family],
                        replacements=_replacements(lower[family], rows),
                        end=None,
                    )
                    cleared[key] = old
                    history.append(old)
                elif not suppressed and key in cleared:
                    why = (
                        "underlying_ended"
                        if family not in lower
                        else "disagreement_returned"
                    )
                    cleared.pop(key)["end"] = change(why)
            # Reissues need no extra detection, but their exact selectors
            # still determine whether a later withdrawal was operative.
            prior_report = None

            def previous_report():
                nonlocal prior_report
                if prior_report is None:
                    prior_report = report(
                        design, project, at - 1, name,
                        option=who if name == "option" else None, method=method,
                        interpretation=interpretation, version=version,
                    )
                return prior_report

            withdrawing = any(e.op == "withdraw" for e in batch)
            families = current.keys() | {f for a, f in active if a == address}
            for family in sorted(families):
                key = address, family
                old = active.get(key)
                found = current.get(family, [])
                shared = _equivalent(lower.get(family), found)
                limited = _uncertain(result, family)
                prior = (
                    next(
                        (
                            v["findings"]
                            for v in reversed(old["changes"])
                            if v.get("findings")
                        ),
                        [],
                    )
                    if old
                    else []
                )
                if prior and withdrawing:
                    prior = _families(previous_report()).get(family, prior)
                relevant = _relevant(batch, address, found + prior + limited)
                if not found or shared:
                    if old:
                        if limited:
                            if old["changes"][-1]["cause"] != "limited":
                                old["changes"].append(
                                    dict(change("limited"), limitations=limited)
                                )
                        else:
                            why = (
                                "handed_over"
                                if shared
                                else _ending(result, family, prior, relevant, previous_report)
                            )
                            old["end"] = change(why)
                            active.pop(key)
                    continue
                if not old:
                    # Purely direct pairs already have an addressed Design period.
                    if not any(f["support"] for f in found):
                        continue
                    old = dict(
                        address=address,
                        kind="chain",
                        unit=family,
                        begin=change(_causes(relevant)),
                        changes=[],
                        end=None,
                    )
                    history.append(old)
                    active[key] = old
                previous = old["changes"][-1] if old["changes"] else {}
                prior_findings = previous.get("findings", [])
                if previous.get("limitations") != limited or (
                    prior_findings != found and (
                        not prior_findings
                        or _detection_basis(design, prior_findings) != _detection_basis(design, found)
                    )
                ):
                    cause = (
                        "initial"
                        if not previous
                        else "restored"
                        if previous["cause"] == "limited"
                        else "support"
                    )
                    old["changes"].append(
                        dict(change(cause), findings=found, limitations=limited)
                    )
        if save is not None or stop is not None:
            checkpoint = tuple(history)
            if save is not None:
                save(at, checkpoint)
            if stop is not None and stop(at, checkpoint):
                break
    return deepcopy(tuple(history))


def _replacements(findings, rows):
    changed = []
    for finding in findings:
        for old in finding["basis"]:
            if old.get("@ref") != "assertion":
                continue
            field = Field(old["item"], old["source"], old.get("property"))
            origins = {o for p in rows.get(field, ()) for o in p.origins}
            records = [as_ref(o) for o in sorted(origins, key=repr)]
            pair = dict(displaced=old, replacements=records)
            if records and old not in records and pair not in changed:
                changed.append(pair)
    return changed


def compare(design, project, at, before, after, **filters):
    """Return support losses with the local statement that displaced a base link."""
    left = report(design, project, at, **before, **filters)
    surviving = {tuple(f["family"]): [] for f in left["findings"] if f["support"]}
    right, rows = _evaluate(design, project, at, surviving=surviving, **after, **filters)
    result = compare_chains(left, right)
    result["lost_routes"] = []
    for f in left["findings"]:
        remaining = surviving.get(tuple(f["family"]), ())
        lost = [hop for hop in f["support"] if hop not in remaining]
        if lost and not _uncertain(right, tuple(f["family"])):
            result["lost_routes"].append(
                dict(
                    family=f["family"], lost=lost, replacements=_replacements([f], rows)
                )
            )
    return result
