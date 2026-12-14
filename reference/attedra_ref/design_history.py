"""Addressed event-time periods for the direct comparison model.

Each rebuild sweeps effective ticks in order, not receipt order. Periods are
local to the sweep. Previously returned histories and exact reviews never
mutate when a correction reconstructs the current account.
"""
from collections import defaultdict
from itertools import product

from .design import Field, Selector
from .errors import WriteError

BASE = ("base", None)
LIVE = {"open", "accepted", "ambiguous"}


def _origins(finding):
    return {selector for candidates in finding[1] for p in candidates for selector in p.origins}


def listed(period, tick):
    """Only the current story of an open family counts in a work list (§9.5.3)."""
    return (period["begin"]["at"] <= tick
            and (not period["end"] or tick < period["end"]["at"])
            and ("superseded" not in period or tick < period["superseded"]["at"]))


def _values(finding):
    # A reissue of the same typed positions leaves the review on its story.
    # Its original exact citations remain frozen on the review event.
    return tuple(tuple(p.meaning() for p in side) for side in finding[1])


def _reviews(d, project, tick):
    groups = defaultdict(list)
    for review in d._through(tick, "review"):
        saved = review.data
        if "detection" in saved:
            continue  # The carried family has its own addressed proof and history.
        if saved["address"] == BASE or saved["project"] == project:
            groups[saved["address"], "conflict", saved["family"]].append(review)
    return groups


def _covers(review, period):
    # A backfill can move the beginning. A review effective during this
    # period still belongs to it unless it prompted the successor itself.
    begin = period["begin"]
    return (review.at >= begin["at"] and review.ref not in begin.get("prior_reviews", ())
            and (review.data["begin"] == begin["at"] or not period["related"]))


def _ending_origins(finding, tick):
    """Exact competing carriers that can align or remove a side at this tick."""
    return tuple(sorted({
        o for left, right in product(*finding[1])
        if (left.state != "stated" or right.state != "stated" or left.meaning() == right.meaning())
        for p in (left, right) if p.at == tick for o in p.origins
    }, key=repr))


def _frames(d, project, tick):
    """Only active options own work. An ended line retains historical frames."""
    directed = "directed", project
    work = {BASE: d._derive_work(tick, "base", project),
            directed: d._derive_work(tick, "directed", project)}
    status = {}
    for e in d._through(tick, "declare"):
        if e.data["project"] != project or e.data["combination"]:
            continue
        line = e.ref.item
        address = "option", line
        status[address] = d.standing(line, tick)
        if status[address] in LIVE:
            work[address] = d._derive_work(tick, "option", project, line)
        else:
            work[address] = work[directed]
    return work, status


def _units(d, project, tick, frames, status):
    """Local units only. The same conflict may appear in many inherited lists."""
    current = {}
    for address, result in frames.items():
        if address in status and status[address] not in LIVE:
            continue
        below = []
        if address[0] == "option":
            line = d._lines[address[1]].data
            below = [("option", x) for x in line["parents"] if status.get(("option", x)) == "open"]
            if line["source"]:
                lower = "option", line["source"]
                below = [("directed", project)]
                if status.get(lower) in LIVE:
                    below.append(lower)
            if not below:
                below = [("directed", project)]
        elif address != BASE:
            below = [BASE]
        removal = ("against_removal", "listed_against_removal")
        if result["clearings"] or any(result[k] for k in removal):
            rows = d.read(tick, address[0], project=project,
                          option=address[1] if address[0] == "option" else None)
        for family, finding in result["findings"].items():
            if address in result["addresses"][family]:
                current[address, "conflict", family] = _origins(finding), finding[0]
        for family in result["clearings"]:
            item, prop, left, right = family
            proof = {o for source in (left, right) for p in rows.get(Field(item, source, prop), ())
                     for o in p.origins}
            current[address, "clearing", family] = proof, "clear"
        for kind in removal:
            for unit, owners in result[kind].items():
                if address in owners:
                    proof = {o for p in rows[unit[0]] for o in p.origins}
                    if isinstance(unit[1], Selector):
                        proof.add(unit[1])
                    else:
                        proof.update(o for k, values in rows.items() for p in values for o in p.origins
                                     if k.item == unit[0].item and k.source == unit[1])
                    current[address, kind, unit] = proof, "open"
        for req, answer in result["answers"].items():
            if address == BASE:
                if answer["state"] != "fulfilled":
                    current[address, "request", req] = {Selector(req)}, answer["state"]
            elif not any(answer == frames[other]["answers"][req] for other in below):
                # The local terminal record suppresses an inherited open one.
                current[address, "request_" + answer["state"], req] = (
                    set(answer.get("evidence", ())) | {Selector(req)}, answer["state"])
    for need, supports in frames[BASE]["duties"].items():
        current[BASE, "duty", need] = {Selector(q) for q in supports}, "open"
    for pair in d.requirement_conflicts(tick, project):
        current[BASE, "requirement_conflict", tuple(sorted(pair, key=repr))] = set(pair), "open"
    return current


def _records(d, events, address, kind, unit, evidence):
    """Choose the changing evidence, excluding unrelated writes sharing the date."""
    if address[0] == "option":
        for e in events:
            if e.op == "declare" and e.ref.item == address[1]:
                return (e.ref,)
    refs = {o.ref for o in evidence}
    tick = events[0].at
    if kind in ("duty", "requirement_conflict"):
        demanded = {unit} if kind == "duty" else set(unit)
        for decision in d._through(tick, "direct", "support"):
            for n in decision.data.needs:
                if n.expectation in demanded:
                    refs.add(decision.ref)
                    refs.update(o.ref for o in d._evidence(decision, n, tick)[1])
    if kind == "request":
        refs.update(o.ref for o in d.answer(unit, tick).get("evidence", ()))
    candidates = set()
    for e in events:
        if e.ref in refs or e.ref == unit:
            candidates.add(e.ref)
        if (e.op == "cancel" and e.data in refs) or (e.op == "release" and e.data == unit):
            candidates.add(e.ref)
        if kind in ("conflict", "clearing"):
            if (e.op == "withdraw" and e.data in evidence
                    and (e.ref.option is None or e.ref.option == address[1])):
                candidates.add(e.ref)
            if (e.op == "state" and e.ref.item == unit[0] and e.ref.source in unit[2:]
                    and (e.data is None or unit[1] in e.data)
                    and (e.ref.option is None or any(r.option == e.ref.option for r in refs))):
                candidates.add(e.ref)
            if address != BASE and e.op in ("direct", "support") and any(
                    n.field.item == unit[0] and n.field.prop in (None, unit[1])
                    and n.field.source in unit[2:] for n in e.data.needs):
                candidates.add(e.ref)
    if not candidates:
        candidates = {e.ref for e in events if e.op in ("direct", "cancel", "retire", "consider", "release")}
    if not candidates:
        candidates = {e.ref for e in events}
    return tuple(sorted(candidates, key=repr))


def _same_conflict(d, tick, family, before, after, receiving):
    """An address change must preserve both positions under §13.6.

    A directive adds its support to the selected origins. Capture substitutes
    the qualifying issued selector for the projection. No other substitution
    transfers a story, even if the new value has the same spelling.
    """
    if before is None or before[0] != after[0]:
        return False
    item, prop, *sources = family
    for source, old, new in zip(sources, before[1], after[1]):
        if len(old) != len(new):
            return False
        for a, b in zip(old, new):
            if a.meaning() != b.meaning():
                return False
            if a.origins == b.origins:
                continue
            if receiving != BASE:
                if not a.origins < b.origins or not all(
                        d._events[o.ref].op in ("direct", "support")
                        for o in b.origins - a.origins):
                    return False
                continue
            # Only an actual capture replaces a projected carrier on base.
            matched = False
            for o in a.origins:
                decision = d._account.get(o.ref)
                if decision is None or decision.op not in ("direct", "support"):
                    continue
                for n in decision.data.needs:
                    if (n.field.item, n.field.source) != (item, source) or n.field.prop not in (None, prop):
                        continue
                    state, evidence = d._evidence(decision, n, tick)
                    if state == "captured" and evidence & b.origins:
                        matched = True
            if not matched:
                return False
    return True


def _end_cause(key, status, handed, events):
    address, kind, _ = key
    if handed:
        return "handed_over"
    if address in status and status[address] not in LIVE:
        return "option_" + status[address]
    if any(e.op in ("cancel", "withdraw", "release") for e in events):
        return "withdrawal"
    if kind in ("duty", "request", "requirement_conflict"):
        return "fulfillment"
    if kind == "clearing":
        return "underlying_ended"
    return "alignment"


class _Sweep:
    """A checkpoint is sufficient to recover both open and prior local episodes.

    Rows are in opening order. One episode per key is listed. A reviewed
    predecessor can remain open behind it (§9.5.3) until the disagreement
    actually ends. Never mutate the rows of a saved checkpoint.
    """
    def __init__(self, seed):
        self.periods = list(seed or ())
        self.active = {}
        self.prior = {}
        self.superseded = defaultdict(list)
        for index, p in enumerate(self.periods):
            key = p["address"], p["kind"], p["unit"]
            if p["end"] is None and "superseded" in p:
                self.superseded[key].append(index)
            elif p["end"] is None:
                self.active[key] = index
            else:
                self.prior[key] = p["address"], p["begin"]["at"]

    def _successors(self, d, project, tick, frames, current, events):
        """Split on a material change after review, never on the review alone."""
        boundaries = {}
        for key, reviews in _reviews(d, project, tick).items():
            if key not in current:
                continue
            address, _, family = key
            index = self.active.get(key)
            # A revision can share the very first tick with the review.
            # Record it on the opening edge without an empty earlier period.
            period = self.periods[index] if index is not None else dict(begin=dict(at=tick), related=())
            finding = frames[address]["findings"][family]
            if finding[0] == "ambiguous":
                continue  # A possible alignment cannot prove a new disagreement.
            values = _values(finding)
            changed = [r for r in reviews if _covers(r, period) and _values(r.data["basis"]) != values]
            if not changed:
                continue
            prior = tuple(sorted((r.ref for r in changed), key=repr))
            origins = {o.ref for r in changed
                       for side, old, new in zip(finding[1], _values(r.data["basis"]), values) if old != new
                       for p in side for o in p.origins if o.ref in d._account and d._account[o.ref].at == tick}
            records = (tuple(sorted(origins, key=repr))
                       or tuple(q for q in prior if d._account[q].at == tick)
                       or _records(d, events, *key, _origins(finding)))
            boundary = dict(at=tick, records=records, prior_reviews=prior)
            # Backfilled evidence can already differ at the review boundary.
            # A tied revision is uncertain only at that instant (§7.3.6).
            tied = {r.ref for r in changed if r.at == tick and any(
                not d._precedes(r.ref, ref) and not d._precedes(ref, r.ref) for ref in origins)}
            if tied:
                boundary["tied"] = tuple(sorted(tied, key=repr))
            if index is not None:
                self.periods[index] = dict(period, superseded=boundary)
                self.superseded[key].append(index)
                self.prior[key] = address, period["begin"]["at"]
                del self.active[key]
            boundaries[key] = dict(boundary, cause="statement" if origins else "review_boundary")
        return boundaries

    def step(self, d, project, tick, events):
        """Advance one whole effective tick. A limitation leaves periods intact."""
        try:
            frames, status = _frames(d, project, tick)
        except WriteError as error:
            if error.code != "unordered_control":
                raise
            return {"limitation": error.code}

        current = _units(d, project, tick, frames, status)
        boundaries = self._successors(d, project, tick, frames, current, events)
        departed = self.active.keys() - current.keys()
        incoming = current.keys() - self.active.keys()
        transfers = defaultdict(list)
        departures = {}
        # The receiving option must have actually inherited this directed
        # story before the cancellation. An unrelated rival cannot inherit it.
        cancelled = {e.data: e.ref for e in events if e.op == "cancel"}
        if cancelled:
            for key in incoming:
                address, kind, unit = key
                lower = ("directed", project), kind, unit
                if kind != "conflict" or address[0] != "option" or lower not in departed:
                    continue
                line = address[1]
                if d._lines[line].at >= tick or d.standing(line, tick - 1) not in LIVE:
                    continue
                try:
                    old = d._derive_work(tick - 1, "option", project, line)
                except WriteError as error:
                    if error.code != "unordered_control":
                        raise
                    continue
                if lower[0] not in old["addresses"].get(unit, ()):
                    continue
                prior = self.periods[self.active[lower]]
                records = {cancelled[o.ref] for o in prior["evidence"] if o.ref in cancelled}
                if records:
                    transfers[key].append((lower[0], prior["begin"]["at"]))
                    departures[key] = tuple(sorted(records, key=repr))
        previous = {}
        for key in sorted(departed, key=repr):
            address, kind, unit = key
            index = self.active.pop(key)
            p = self.periods[index]
            matches = [k for k in incoming if k[1:] == key[1:]
                       and status.get(address, "open") in LIVE and (
                           k[0] == BASE or address[0] == "option" and k[0][0] == "directed")]
            # The directive taking a source option's final element closes the
            # source and can transfer its conflict at that very same boundary.
            # Retirement and unrelated directives cannot establish a transfer.
            resolving = set()
            if kind == "conflict" and status.get(address) == "resolved":
                resolving = {e.ref for e in events if e.op == "direct"
                             and d._lines[e.data.line].data["source"] == address[1]}
                lower = ("directed", project), kind, unit
                if resolving and lower in incoming:
                    origins = _origins(frames[lower[0]]["findings"][unit])
                    adopting = resolving & {o.ref for o in origins}
                    if adopting:
                        matches.append(lower)
                        resolving = adopting
            evidence = p["evidence"]
            if kind == "conflict":
                # Episode evidence is cumulative. Only the last effective
                # carriers can be withdrawn or handed over at this boundary.
                if address not in previous:
                    try:
                        rows = d.read(tick - 1, address[0], project=project,
                                      option=address[1] if address[0] == "option" else None)
                        previous[address] = d.compare(rows)
                    except WriteError as error:
                        if error.code != "unordered_control":
                            raise
                        # The prior limitation cannot prove equivalence.
                        previous[address] = {}
                before = previous[address].get(unit)
                if before is not None:
                    evidence = _origins(before)
                matches = [k for k in matches if _same_conflict(
                    d, tick, unit, before, frames[k[0]]["findings"][unit], k[0])]
            for other in matches:
                transfers[other].append((address, p["begin"]["at"]))
            refs = (tuple(sorted(resolving, key=repr)) if resolving
                    else _records(d, events, *key, evidence))
            cause = _end_cause(key, status, matches, [e for e in events if e.ref in refs])
            if cause == "underlying_ended" and unit in frames[address]["findings"]:
                cause = "disagreement_returned"
            end = dict(at=tick, cause=cause, records=refs)
            if p.get("uncertain"):
                end["candidates"] = p["uncertain"] + (tick,)
                if kind == "conflict" and len(p["uncertain"]) > 1:
                    causes = {}
                    for t in p["uncertain"]:
                        rows = d.read(t, address[0], project=project,
                                      option=address[1] if address[0] == "option" else None)
                        causes[t] = _ending_origins(d.compare(rows)[unit], t)
                    causes[tick] = tuple(
                        Selector(ref, unit[1]) if d._account[ref].op == "state"
                        and unit[1] in (d._account[ref].data or {}) else Selector(ref)
                        for ref in refs
                    )
                    end["candidate_origins"] = causes
            self.periods[index] = dict(p, end=end)
            for older in self.superseded.pop(key, ()):
                self.periods[older] = dict(self.periods[older], end=end)
            self.prior[key] = address, p["begin"]["at"]
        for key in sorted(current, key=repr):
            address, kind, unit = key
            proof, state = current[key]
            if key not in self.active:
                related = transfers[key]
                if key in self.prior:
                    related.append(self.prior[key])
                refs = _records(d, events, *key, proof)
                ops = {e.op for e in events if e.ref in refs}
                cause = ("declaration" if "declare" in ops else "directive" if "direct" in ops
                         else "consideration" if "consider" in ops
                         else "fulfillment" if kind == "request_fulfilled" else "statement")
                begin = dict(at=tick, records=refs, cause=cause)
                if key in departures:
                    begin.update(records=departures[key], cause="withdrawal")
                p = dict(address=address, kind=kind, unit=unit,
                         begin=boundaries.get(key, begin), end=None,
                         evidence=(), related=tuple(related))
                self.active[key] = len(self.periods)
                self.periods.append(p)
            index = self.active[key]
            p = self.periods[index]
            evidence = tuple(sorted(set(p["evidence"]) | proof, key=repr))
            if evidence == p["evidence"] and ("uncertain" in p) == (state == "ambiguous"):
                continue
            updated = dict(p, evidence=evidence)
            if state == "ambiguous":
                if kind == "conflict" and p.get("uncertain"):
                    if _ending_origins(frames[address]["findings"][unit], tick):
                        updated["uncertain"] = p["uncertain"] + (tick,)
                else:
                    updated.setdefault("uncertain", (tick,))
            else:
                # A later definite conflict supersedes the intermediate uncertainty.
                updated.pop("uncertain", None)
            self.periods[index] = updated
        return frames

    def attach_reviews(self, d, project, tick, frames):
        """Review links are part of work snapshots, never of period identity."""
        groups = _reviews(d, project, tick)
        for result in frames.values():
            result["reviews"] = {}
            for family, owners in result["addresses"].items():
                matching = set()
                tied = set()
                for owner in owners:
                    key = owner, "conflict", family
                    if key not in self.active or key not in groups:
                        continue
                    period = self.periods[self.active[key]]
                    if period["begin"]["at"] == tick:
                        tied.update(period["begin"].get("tied", ()))
                    values = _values(result["findings"][family])
                    matching.update(r.ref for r in groups[key] if _covers(r, period)
                                    and _values(r.data["basis"]) == values)
                if matching:
                    result["reviews"][family] = tuple(sorted(matching, key=repr))
                if tied:
                    result.setdefault("review_ties", {})[family] = tuple(sorted(tied, key=repr))


def _sweep(d, project, *, start=None, seed=None, snapshots=None, save=None, stop=None):
    state = _Sweep(seed)
    grouped = defaultdict(list)
    for e in d._account.values():
        if start is not None and e.at < start:
            continue
        if e.op not in ("correct", "issue", "distribute", "register"):
            grouped[e.at].append(e)
    for tick in sorted(grouped):
        frames = state.step(d, project, tick, grouped[tick])
        if snapshots is not None:
            if "limitation" not in frames:
                state.attach_reviews(d, project, tick, frames)
            snapshots[tick] = frames
        if save is not None or stop is not None:
            checkpoint = tuple(state.periods)
            if save is not None:
                save(tick, checkpoint)
            if stop is not None and stop(tick, checkpoint):
                return checkpoint
    return tuple(state.periods)


def incremental(d, project, *, start=None, seed=None, save=None, stop=None):
    """Recompute periods from the first affected effective tick, inclusive.

    Supply the complete period tuple immediately before start, including closed
    episodes and only the evidence known through that boundary. An empty seed
    starts with no episodes. With start omitted, sweep all effective ticks.

    After each relevant tick call save(tick, periods), then stop(tick, periods).
    A true stop result returns that prefix, leaving tail reuse to the caller.
    Checkpoint rows are shared read-only data. Subsequent steps replace changed
    rows and never mutate a supplied seed or a previously emitted checkpoint.
    """
    return _sweep(d, project, start=start, seed=seed, save=save, stop=stop)


def rebuild(d, project):
    """Create comparable immutable snapshots and one period per local episode."""
    snapshots = {}
    periods = _sweep(d, project, snapshots=snapshots)
    return snapshots, periods


def audit(d, project, address):
    """Replay and also verify interval membership independently at every event boundary."""
    expected, periods = rebuild(d, project)
    actual = d._snapshots[project]
    discrepancies, unavailable = [], []

    def include(key):
        return address is None or key == address

    recorded = [p for p in d._periods[project] if include(p["address"])]
    if recorded != [p for p in periods if include(p["address"])]:
        discrepancies.append({"reason": "period_history"})
    for p in recorded:
        if p["end"] and p["begin"]["at"] >= p["end"]["at"]:
            discrepancies.append({"reason": "invalid_period", "address": p["address"], "unit": p["unit"]})
        for edge in (p["begin"], p["end"]):
            if edge and (not edge["records"] or any(
                    q not in d._account or d._account[q].at != edge["at"] for q in edge["records"])):
                discrepancies.append({"reason": "invalid_evidence", "address": p["address"],
                                      "at": edge["at"], "unit": p["unit"]})
    for tick in sorted(expected.keys() | actual.keys()):
        if tick not in expected or tick not in actual:
            discrepancies.append({"at": tick, "reason": "snapshot"})
            continue
        frames = expected.get(tick, {})
        if "limitation" in frames:
            unavailable.append({"at": tick, "reason": frames["limitation"]})
            continue
        open_periods = defaultdict(list)
        for p in recorded:
            if listed(p, tick):
                open_periods[p["address"], p["kind"]].append(p["unit"])
        for key, data in frames.items():
            if not include(key):
                continue
            if actual.get(tick, {}).get(key) != data:
                discrepancies.append({"at": tick, "address": key, "reason": "work_list"})
            projected = {kind: {f for f, owners in data[table].items() if key in owners}
                         for kind, table in (("conflict", "addresses"), ("against_removal", "against_removal"),
                                             ("listed_against_removal", "listed_against_removal"))}
            active = key[0] != "option" or d.standing(key[1], tick) in LIVE
            projected["clearing"] = set(data["clearings"]) if active else set()
            if key == BASE:
                projected["request"] = set(data["requests"])
                projected["duty"] = set(data["duties"])
                projected["requirement_conflict"] = {tuple(sorted(pair, key=repr))
                                                     for pair in d.requirement_conflicts(tick, project)}
            for kind, wanted in projected.items():
                held = open_periods[key, kind]
                if wanted != set(held) or len(held) != len(wanted):
                    discrepancies.append({"at": tick, "address": key, "kind": kind, "reason": "ownership"})
    return dict(differences=discrepancies, unverified=unavailable)
