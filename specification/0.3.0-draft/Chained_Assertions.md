# Attedra 0.3.0 · §14 Chained assertions

**Review draft · 14 December 2026** · [Status and amendments to §§1–13](README.md)

A schedule names Detail A for Door 105. The detail shows no acoustic seal. A plan assigns the door to a room whose acoustic class calls for a seal. Which door is affected, which documents disagree, and what would a proposed revision change?

The answer should fit on one line, with enough evidence behind it to defend every step.

> **Door 105 · acoustic seal** — A-501 shows no seal on Detail A. Specification 08 calls for one for doors to rooms of class STC 35. Three references connect these statements to Door 105. The detail and the specification still disagree in the issued design.

This draft gives that comparison and the resulting work one deterministic meaning. An agent can help find the references and propose a revision. The project record supplies the answer with the agent disconnected.

**How to read this section.** Clause numbers and cross-references within §14 are local. For example, clause 5.4 is §14.5.4. References to base rules and design options use their own section numbers. Apply the [amendments](README.md) first. The [worked example](#2-c01--door-105) and [static derivation check](check_derivation.py) illustrate the rules. Cases C01–C40 specify expected observations. Implementation coverage is reported separately.

## 1. Contract and boundary

**1.1** A *place* is an Item and a property. A *link* is a sourced property that names one or more Items. A *carry rule* is a sourced statement specifying exactly what value can cross a particular kind of link, in which direction and with which comparison. A *side* is a value available for comparison at a place, including its original position, role and evidence. A *finding* is one incompatible pair of sides there. A *story* is a recorded history of disagreement in one family. Several findings can keep one story open.

**1.2** A read MUST compute all applicable sides in one resolved frame. Distance zero is the direct case. At any greater distance a side must have a finite derivation from an eligible ground position. No maximum distance belongs to the semantics. Silence supplies no side. No rule gives priority to a source. A carried value never enters a submitted position, asserts a fact on behalf of another document, alters a change comparison, qualifies an issuer, captures a directive or fulfills an expectation. A missing answer and an answer that conflicts are separate outcomes.

**1.3** The store retains Items, Connections and Assertions. The exact key remains `(item, context, source, option)`. Derived sides and paths need no persistent identity. Detection, review and transition records preserve the evidence actually used. A read writes nothing. First detection remains an attributable application decision under base §7.2.8. After first detection, maintenance is mandatory. Every result MUST distinguish current findings, recorded work and limits on what was examined.

**1.4** The scope excludes geometry inference, product certification, multi-input arithmetic, default precedence such as “typical unless noted”, conditional code interpretation, confidence-weighted truth and automatic adoption. An independently issued model export may supply links. Clauses in these examples are hypothetical project evidence.

## 2. C01 — Door 105

All named Items exist. The contexts below are published, ordered before the cutoff and visible in the record. Project P contains Door 105 and Room 12 by active Connections. Detail A and the class Item can be in a shared library. These eight 0.3.0 Assertions are the domain input. As elsewhere in this draft, examples omit unrelated definitions and issuance metadata.

```json
[
  {"item":"door-105","context":"schedule-issue-1","source":"A-601","option":null,
   "values":{"detail":{"@ref":"item","id":"detail-A"}}},
  {"item":"detail-A","context":"issue-01","source":"A-501","option":null,
   "values":{"acoustic_seal":false}},
  {"item":"door-105","context":"plan-issue-1","source":"A-101","option":null,
   "values":{"room":{"@ref":"item","id":"room-12"}}},
  {"item":"room-12","context":"acoustic-issue-1","source":"AC-1","option":null,
   "values":{"acoustic_class":{"@ref":"item","id":"stc-35"}}},
  {"item":"stc-35","context":"spec-issue-1","source":"spec-08","option":null,
   "values":{"door_acoustic_seal":true}},
  {"item":"rule-detail","context":"notes-issue-1","source":"A-001","option":null,
   "values":{"carry":{"@carry":{"scope":{"@ref":"item","id":"P"},
    "along":"detail","toward":"referrer","pairs":[["acoustic_seal","acoustic_seal","equal"]]}}}},
  {"item":"rule-class","context":"spec-issue-1","source":"spec-08","option":null,
   "values":{"carry":{"@carry":{"scope":{"@ref":"item","id":"P"},
    "along":"acoustic_class","toward":"referrer","pairs":[["door_acoustic_seal","door_acoustic_seal","equal"]]}}}},
  {"item":"rule-room","context":"spec-issue-1","source":"spec-08","option":null,
   "values":{"carry":{"@carry":{"scope":{"@ref":"item","id":"P"},
    "along":"room","toward":"referrer","pairs":[["door_acoustic_seal","acoustic_seal","equal"]]}}}}
]
```

The report request fixes a cutoff so a future backfill can be tested against the same question.

```json
{
  "read":"chain_report",
  "frame":{
    "scope":{"@ref":"item","id":"P"},
    "cutoff":"2026-11-18T16:00:00-08:00",
    "perspective":"record",
    "interpretation":null,"interpretation_version":null,
    "design":{"mode":"base"}
  },
  "property":"acoustic_seal"
}
```

| Starting evidence | First hop | Second hop | Value at `door-105.acoustic_seal` |
|---|---|---|---|
| A-501, Detail A | Schedule `detail`, rule-detail | — | `false` |
| spec-08, STC 35 | AC-1 `acoustic_class`, rule-class, arriving at Room 12 | A-101 `room`, rule-room | `true` |

The report has one conflict, one group and one affected Item. A trace returns two ground positions and all three hops. Here is the finding with its shortest routes expressed as indices into `support`. This excerpt omits the report envelope and the scope witnesses described in §5.

```json
{
  "item":"door-105","property":"acoustic_seal","kind":"conflict","distance":3,
  "inherited":false,
  "sides":[
    {"role":"plain","value":false,"route":[0],
     "end":{"@ref":"assertion","item":"detail-A","context":"issue-01","source":"A-501","option":null,"property":"acoustic_seal"}},
    {"role":"plain","value":true,"route":[1,2],
     "end":{"@ref":"assertion","item":"stc-35","context":"spec-issue-1","source":"spec-08","option":null,"property":"door_acoustic_seal"}}
  ],
  "support":[
    {"link":{"@ref":"assertion","item":"door-105","context":"schedule-issue-1","source":"A-601","option":null,"property":"detail"},
     "rule":{"@ref":"assertion","item":"rule-detail","context":"notes-issue-1","source":"A-001","option":null,"property":"carry"},"pair":0},
    {"link":{"@ref":"assertion","item":"room-12","context":"acoustic-issue-1","source":"AC-1","option":null,"property":"acoustic_class"},
     "rule":{"@ref":"assertion","item":"rule-class","context":"spec-issue-1","source":"spec-08","option":null,"property":"carry"},"pair":0},
    {"link":{"@ref":"assertion","item":"door-105","context":"plan-issue-1","source":"A-101","option":null,"property":"room"},
     "rule":{"@ref":"assertion","item":"rule-room","context":"spec-issue-1","source":"spec-08","option":null,"property":"carry"},"pair":0}
  ]
}
```

A direct read of the door's submitted seal values stays empty. Removing the room-class link removes the second derivation. Removing only its Connection to a reporting folder affects membership. If that Connection also determines rule scope, §4.3 governs applicability. These are distinct changes with distinct records.

## 3. Write grammar and validation

**3.0 Explicit vocabulary.** Determine executable meaning from the record's immutable origin format under the amendment to §13.1. A recognized reference in earlier evidence can still be a link. An old extension with the shape of a rule cannot supply a rule. Check eligibility per origin before combining equal contributions. A correction cannot silently activate an earlier extension. Cite a separate native issuance to introduce the rule.

**3.1 Link.** Only an ordinary property whose entire current value is an Item reference or a flat list of Item references may instantiate a link. The same pair may have independent links from different communications. Each list entry has a zero-based index. Duplicates retain their index for audit and add no extra side. Replacing a list replaces it whole. Empty lists and explicit null supply zero links. A string, nested bag of references, artifact, Connection or Assertion reference cannot instantiate a hop. For a relevant `along` value of the wrong shape, report `invalid_link_value` for the affected application. Unresolved exact references fail normal write validation. Other property uses of the same name remain ordinary data.

**3.2 Carry form.** A native rule is an ordinary property's whole value, an object with the single member `@carry`. In C01 the property is called `carry`. A different property name can hold a different rule. The body has exactly the following fields.

| Member | Required shape | Effect |
|---|---|---|
| `scope` | One resolvable Item reference | Each receiving Item must be a member at the evaluation instant. |
| `along` | A nonempty ordinary property name | Reads a link of this name. |
| `toward` | `referrer` or `referent` | For X pointing to Y, carry Y to X or X to Y respectively. |
| `pairs` | Nonempty ordered array of distinct triples `[input, output, test]` | First two entries are nonempty ordinary property names. Test is `equal`, `at_least` or `at_most`. Use explicit `equal` for identity. |

Names are exact, case-sensitive strings. Property names beginning with `@` and the literal `*` are forbidden in these fields. There is no pattern matching. The test operates at the receiver. A rule may rename a property without changing the submitted value. It cannot generate an Item, construct another rule or synthesize a link. This draft allows multiple rules on one Item and ordinary properties alongside them. An Item's kind enables no behavior.

**3.3 Placement.** Permit this value on a dated domain statement issued by a communication different from its subject, in the corresponding required value of an option directive or expectation, and within a valid replacement correction to one of those records. Detection evidence may preserve the original value inside `@chain` as inert data. The effect of an expectation is confined to §4.2. Reject executing a form inside another structured domain value, inside a link list, as a top-level reserved sibling of properties, or inside another instruction. Invalid native forms, unknown tests, extra fields, missing selectors or misused reserved members fail the entire write as `invalid_carry` or the corresponding base reference error. Reject even if another rule could supply identical results.

**3.4 Force.** Resolve a rule per subject, source and ordinary property under the same temporal rules as a link. An omitted property carries. A replacement supersedes the earlier rule. A current non-rule value displaces it and is reported as `rule_replaced` where relevant. Null explicitly clears that property. Withdrawing its latest carrier gives no rule until another statement. A correction reconstructs prior history. Rules from different sources all apply. Unequal rule values on the same Item and property are also comparable as direct claims. Comparing rule values uses their structure under the base equality rules. Interpreting two values as equal cannot activate, suppress or rewrite a rule's operational fields.

**3.5 Authorship.** A source may state a rule directly. Where the logic is a project convention, the adopting communication is its source. A proposed rule or link belongs to the issuer of the proposal on a design option. No inference by a recorder is grounds for attributing it to a drawing. A responsible document's later issue on base is independently citable.

## 4. One frame throughout a derivation

**4.1 Resolve once.** At one consistent read of the store, resolve the scope, cutoff, perspective, interpretation and design under base §4.6 and options §13. Resolve `now` once. Reconstruct corrected event time and establish which communications and acts are visible in that perspective. Distribution restricts eligible premises in a participant read. It does not move publication dates. An exact reference can explain an exclusion without its target becoming effective. Use the same admissible history for every end, hop, normalization, role, decision and scope test contributing to a finding.

**4.2 Choose premises.** For each relevant subject, source and property, use the resolved position of the selected design. Each eligible issued position is a ground. Keep exact line origins, displacements, withdrawals and corrections. A whole-Item removal masks that source's previous links and rules as well as its values. Treat it as stated empty at each relevant property, including a property addressed only by an incoming rule. Limit this expansion to names actually submitted, requested or reachable by a rule mapping. A removed Item remains addressable. Other sources may still refer to it.

| Design mode | Permitted inputs to comparisons | Recorded history |
|---|---|---|
| `base` | Issued base positions | Base |
| `governing` | Same issued positions, with decisions and captures disclosed | Base |
| `directed` | Project's directed design including applicable outstanding requirements | Directed design over base |
| `option` | The option's standing design, including inherited lines, selected elements and the directed design according to §13 | Option over the lower histories defined there |
| `preview` | The valid selection on base | Computed only. An unsupported work-list request returns `untracked_selection`. |

A required link, rule, property, removal or act can affect the standing design only where §13 projects it. Each projected ground names the owing source for the comparison and preserves the directive, requirement, exact proposal origin and true issuer separately. Label it `required` even when the proposal and owing document name the same source. Each proof step identifies its own issued, required or hypothetical status. An issuer mismatch alone cannot establish that status. It has no invented issued quad. No projection answers any expectation. An assumption used in a hypothetical comparison is further confined to §10.2. Direct expectation conflicts retain the separate identity and terminal fulfillment rules of base §§6–7.

**4.3 Scope.** Instantiate a rule only where its *receiving* Item belongs to the rule's scope at the evaluation instant. Reporting scope limits where findings are counted. Premises may lie outside it and MUST be identified as such. A shared detail can therefore serve doors in two projects without transferring either project's rules to the other project's doors. A rule whose scope explicitly includes both may apply to both. Each intermediate receiver must independently satisfy its own rule, including Room 12 in C01. Evaluate scope using actual and, in the relevant standing design, required structural acts. Connections convey membership alone. Evidence may be accessible to the kernel yet outside a user's authorization. An adapter MUST restrict the query or return an incomplete answer without providing hidden evidence, as detailed in the companion.

**4.4 Feasible histories.** Preserve the partial order of base §§4.2–4.5. Choose one feasible order per group of tied or overlapping records with all applicable `@after` evidence, ordinals and timing constraints. A choice is shared by all properties of the same Assertion and by all uses of an issuance, link, rule or control. A design ambiguity is resolved only by a candidate that §13 permits. Never combine mutually exclusive lines. Keep the choice consistent through time when deriving a period. For example, tied `(detail X, seal false)` and `(detail Y, seal true)` against X false and Y true yield agreement twice. Picking the later link and later seal independently invents two conflicts.

Compare each complete feasible candidate separately. For each requested fact report the common result if every candidate agrees, with all alternative origins grouped by candidate. Where results differ, return `ambiguous` with the witnesses for each, including the candidate with no finding if any. An ambiguity in origin alone need not make the count ambiguous. If there is no feasible history, report `inconsistent_order` as a limitation and refuse a new native write introducing a provable order cycle. If computation cannot finish, report `evaluation_limit` with the unfinished scope. Exhausting a budget after one possible history proves no common result. The implementation SHOULD partition independent components before enumerating orderings.

## 5. Derivation and evidence

**5.1 Ground and role.** Within one candidate define the origin position `G = (source, item, property)`. The selected line and exact current Assertion identify supporting evidence. Equal maximal contributions to one position retain all origins. A side's key is `(receiving item, receiving property, G, role)`. Its value is the ground value. Its role is one of `plain`, `at_least` and `at_most`. The descriptor of a required ground in §4.2 replaces an issued carrier where needed. A base and alternative position cannot be spliced into one side.

For every applicable mapping build a directed edge between places. A hop cites a link selector, list index if applicable, rule selector, pair index and the receiver's membership evidence. Resolve all edges from the direct positions of §4. Carrying a reference-shaped value makes it comparable at the receiver without creating a new edge. A carry form itself participates in direct comparison only.

**5.2 Role composition.** The input role is the row and the edge test is the column.

| Incoming | `equal` | `at_least` | `at_most` |
|---|---|---|---|
| `plain` | `plain` | `at_least` | `at_most` |
| `at_least` | `at_least` | `at_least` | stop |
| `at_most` | `at_most` | stop | `at_most` |

For example, if a room needs at least 35 and its door must meet or exceed the room value, 35 is a valid lower bound for the door. Knowing only that the door may be below the room value gives no lower or upper bound for it from 35. A stop contributes no side on that path. Expose `opposed_bounds` on the trace. This is a defined absence of implication, distinct from a comparison that requires an unavailable interpretation.

**5.3 Closure.** Take the least set containing the eligible ground sides and closed under §5.2. This work queue is one equivalent algorithm. The state includes neither distance nor a list of previous hops.

```text
seen = set of all eligible ground keys at their own places with role plain
pending = queue(seen)
proof = empty relation
while pending has a key:
    take s from pending
    for each applicable outgoing edge h from place(s):
        t_role = compose(role(s), test(h))
        if t_role is stop or ground(s) is a carry form: continue
        t = (destination(h), ground(s), t_role)
        add (s, h, t) to proof even when t is already in seen
        if t is new:
            add t to seen
            append t to pending
compare sides grouped by receiving place
```

With `G` eligible ground positions and `P` distinct reachable places in a finite candidate, at most `3 × G × P` keys can enter the queue. Every addition has a ground or a predecessor already reached. By induction on path length every finite admissible derivation is covered. In a cycle the closing edge can add evidence without adding a new state. Removing the sole ground of a cycle leaves it unsupported. An implementation that retains a count for each incoming edge must still demonstrate grounding after deletion.

**5.4 Proof.** For each received side, start at its state and retain the backward-reachable proof relation for its ground. A node is justified by an eligible ground or by one of its incoming derivations. Each derivation jointly requires its predecessor, link, rule, relevant mapping and membership. Distinguish alternatives from premises that must hold together. Interpret recursive evidence by the same least closure. Paths are finite walks in this graph. A loop is never independent evidence. A trace MUST disclose cyclic support without attempting to enumerate every walk. Use a shortest path from a ground as the display witness. A proof may have several shortest paths.

Each terminal side includes `end` (an exact property selector for an issued origin), `role`, `value` and `route`. Include all other co-supplying selectors in `origins` where applicable. For a projected ground, `end` identifies the actual requirement selector and `origin_kind` is `required` with the §4.2 witnesses. An empty whole-Item record is referenced as a whole with the compared property alongside it. Every step in `route` is an index into the finding's `support` array. Include a separate `states` and `edges` relation for graphs with alternative paths, cycles or otherwise nonunique reconstruction. States carry the side key and exact origin descriptors. Each edge indexes a source state, a hop in `support` and a destination state. Scope witnesses identify the effective Connection pairs and relevant acts, with alternatives represented as a graph as well. Also keep corrections, normalizations, order choices, designation of outside-scope evidence and causal option controls. Every indispensable dependency must be recoverable without relying on a mutable application cache.

**5.5 Distance and identity.** The distance of a comparison is the sum of the two shortest admissible distances in the same candidate. Compute distances by breadth-first search after closure or an equivalent method. One finding key is the meeting place, unordered pair of ground positions with their respective roles, and finding kind. Multiple routes change support and possibly distance. They do not multiply a finding. Use a deterministic order for display, for example lexicographic comparison of UTF-8 strings in the tuple of source, Item, property, role, then exact selectors and hop indices, using base before a named line. Display order resolves no chronology, priority or tie. If distances vary by feasible history report each candidate distance.

## 6. Comparison

**6.1 Pairing.** For every unordered pair at the same place with different ground positions perform the following test once. Two routes from a single ground may lead to different roles. Comparing that ground with itself is forbidden. One communication can be on both sides where its statements about different Items or properties meet. A known explicit empty conflicts with a populated plain value under the usual literal rules. Missing or withdrawn premises are absent.

| Roles | Condition for a finding | Kind |
|---|---|---|
| plain and plain | Unequal under the applicable equality comparison | `conflict` |
| plain and at_least | Value below the minimum | `below` |
| plain and at_most | Value above the maximum | `above` |
| at_least and at_most | Minimum exceeds maximum | `excluded` |
| Two minima or two maxima | Compatible as constraints in the same domain, no comparison needed | None |

Each applicable constraint must be tested against the available values. A value of 32 against minima 30 and 35 fails only 35. Equality at either limit passes. A bound between statements creates no expectation or obligation. The project may issue a separate directive.

A comparison with two different grounds from the same source is an internal inconsistency when the test fails. Keep the result kind from the table. Expose the repeated source in the family and both distinct ground selectors in the proof. The same review and period rules apply. Direct comparisons without a carried side still require distinct submitted sources.

**6.2 Interpretation.** Apply the interpretation of the meeting Item and property at the comparison instant under base §§4.6, 5.5 and 7.3.8. Preserve each ground property's original name and unit evidence across renames. Return raw operands, roles, operator, actual interpretation name and version or literal status, any normalization references, and the comparison outcome even when it passes. A user-selected interpretation on a read cannot rewrite a standing story.

For ordered tests require a deterministic, versioned ordering on a declared common quantity or scale. It must define accepted representations, semantic domain, where units come from, conversion, precision and ordering. An explicit dimensionless scale also needs a declaration. Bare numbers do not establish a common unit. Reject booleans as numbers. Unsupported text, null, incomparable scales, conflicting headers, unspecified units and quantities beyond the declared exact arithmetic range yield `not_comparable`. If a named interpretation is unavailable use `interpretation_unavailable` under base §7.6.14. A literal-only request supplies no implicit conversion. A normalization candidate can suggest investigation without changing this outcome.

**6.3 Test interpretation.** For fixtures, `duration-minutes` version `1` accepts a finite exact Attedra number paired with `h` or `min` in an object `{"amount":1,"unit":"h"}` or a bare number with one applicable exact unit-heading selector in the same issuance. The fixture's heading is the ordinary property `duration_unit` on that communication's base self-description. Resolve the heading at the issuance that supplied the effective value. A later issue changing only the heading leaves the earlier value and its heading together. A correction to that earlier heading can change the test. An explicit reissue of the value uses the new issuance. Fail on a conflict between explicit unit and applicable heading. Multiply hours by exactly 60, compare in minutes without floating-point rounding and record the inputs, conversion, output unit, any heading and signed difference (plain minus bound, or upper minus lower). The value `45 min` against `1 h` yields `below` and difference −15. The reverse yields a pass. The same pair of numbers without declarations yields a limitation in both directions. Different scopes may adopt other interpretations without changing these fixture rules.

**6.4 Limit handling.** Emit `{"limitation":"not_comparable","code":"normalization_review_suggested"}` when inspecting the representation or locating a unit may make the test possible. Include the affected comparison, frame and original references. Withhold the code for incompatible kinds of quantity. An agent can inspect the cited evidence. Its suggested reading is never an implicit interpretation. Retain the limitation until the deterministic comparison can actually be evaluated.

## 7. Read contract

**7.1 Operations.** Inputs are named arguments. Each operation takes a frame. Only `compare_chains` takes two, `before` and `after`. A property filter applies at the meeting place, after determining all permissible incoming mappings. Requests may use a member subset of the reporting scope. Neither filter may truncate a derivation.

| Read | Additional inputs | Required result |
|---|---|---|
| `chain_report` | Optional `property` and `items` | All findings and groups in scope, with affected Items, limitations and coverage. Include distance zero once. |
| `chain_trace` | `item` and `property` | Every side, comparison, route graph and exclusion explaining this place, including matches and single sides. |
| `reach` | `origin` as exact property selector | Places supplied by this effective ground, with role, shortest distance and support. List scope exits on the trace. Return `inactive_origin` with reason if superseded or absent. |
| `dead_ends` | Optional `rule` selector | A value can be carried by the mapping but no eligible link supplies a destination. Distinguish a missing edge from an excluded, unsettled or out-of-scope destination. |
| `chain_gaps` | Optional `property`, `items` or a required-link inventory | Open bounds, silent hops and missing links, with exact places and counterpart evidence where known. |
| `compare_chains` | Optional `property`, `items`, projection assumptions per frame | Independent reports, delta in findings and support, and displaced as well as surviving premises. |

The native conflicts read (base §9.4.2) adds the findings of this report for the subject. Merge direct comparisons by identity, preserving absent, expectation and normalized-match sections. Existing submitted positions, changes and fulfilled properties keep their original meanings. A client requesting a direct-only profile receives the restricted coverage explicitly.

**7.2 Envelope.** Return `frame` (or both resolved frames), `complete`, `findings`, `groups`, `ambiguous`, `limitations`, `excluded`, `absent`, `gaps` and `coverage`. Empty lists are explicit. Add the operation's own results, for example `sides` and `comparisons` on a trace. A limitation carries a reason in `limitation`, affected places or scope, and exact records where known. Each ambiguous result lists the alternatives, their common facts and the records that distinguish them. An absent entry names the affected property, source where known, and the withdrawal, omission or removal responsible. A limitation on one comparison MUST leave unrelated results available.

Coverage identifies the reporting membership, effective rule selectors, eligible grounds and units used, plus distinct counts of Items examined, affected Items, evaluated comparisons, unresolved comparisons and gaps. Count logical comparisons separately from executions reused by an optimizer. State which filters and exclusions apply. `complete` is true only if all requested results and evidence for that frame were evaluated and delivered. Fully enumerated ambiguity and a proved gap can occur in a complete report. An unavailable comparison, truncated page or unfinished component makes the delivered result incomplete. Distinguish incomplete delivery from incomplete evaluation. A page may carry totals only if already established for the complete query. An empty report under limited coverage establishes nothing about evidence outside that coverage.

**7.3 Grouping.** Group findings across receiving Items by receiving property, the two ground positions with their roles and effective values, outcome, and actual interpretation including unit basis. Keep exact instances beneath each group. Count distinct affected Items per group and the distinct union for the report. A duplicate route does not increase either. A report may display one conflict for forty doors, with forty distinct places and independent work histories. Changing one room assignment changes only the affected membership and its consequences. Preserve different interpretation or value outcomes in separate groups.

A finding is `inherited` when both sides arrive exclusively over matching final hops from the same set of predecessor places, each predecessor already has the same incompatible pair with those roles and result, and the predecessor distances strictly decrease along the reported explanation. A direct contribution at the destination prevents that mark. Require the actual link, rule and mapping to match across the two sides at each such hop. In a loop, stop marking wherever this strict decrease fails. Name the predecessors. Retain every inherited finding even when all its predecessors fall outside the report. The mark controls display only.

**7.4 Delta.** Match by meeting place and unordered ground positions before testing changes in roles, values, kind, interpretation and routes. Report `introduced`, `cleared`, `persisting` or `changed` plus explicit support changes. If several role pairs coexist, compare the complete sets. A changed ground produces a removal and an addition, relatable through the family. Identify a route loss even if the finding persists on an unchanged base path. Distinguish alignment, loss of applicability, change in reporting membership and a conditional substitution. A limitation or ambiguity cannot prove clearance. Restrict comparisons to the facts established in both runs.

**7.5 Gaps.** A bound without an eligible independent plain answer gives `open_bound`. An active incoming mapping and link with no side at their input, where a counterpart stands at the destination, give `silent_hop` naming the input place. Test it against the full closure. A link property expected by an explicitly supplied inventory but absent on a known Item gives `missing_link`. Without such an inventory the evaluator can show which rooms have no incoming door references, yet cannot infer that every door needs a room assignment. Enumerate exclusions and invalid shapes as such. No lack of evidence becomes proof that a relationship should exist.

For C01 with the detail silent, a coordinator can establish the ordinary `@ask` for `detail-A.acoustic_seal` on A-501, citing the known route and opposing evidence in `@basis`. A qualifying direct `false` answers the request and simultaneously creates a disagreement. The specification's carried `true` can never answer it. A later answer at a different place can remove the gap while leaving this direct request open. Flag the changed basis. Only the existing fulfillment or withdrawal rules change that request.

**7.6 Exchanging a conditional comparison.** For each projected frame in `compare_chains`, supply the resolved frame, interpretation identity and version, snapshot identity and a list of exact `assume_replacement` Assertion references. Resolve each act on a selected option under options §13.7. Its `@targets` list contains one current property selector to displace. Its `@basis` list contains one applicable proposal property selector to supply instead. Verify the same subject and property and preserve the act's actual author. Transmit the referenced records and their immutable formats or resolve them against the same verified snapshot. A bare proposed value is insufficient.

Evaluate each frame independently. Report both selectors and the assumption on every affected proof. For a superseded target, report `stale_assumption` with the superseding evidence. An unavailable dependency makes the affected projection incomplete. Do not fall back silently to the unprojected result. A conditional substitution cannot open or close work. Retrying a comparison has no write effect.

## 8. Recorded conflicts, review and periods

**8.1 Family.** Within one work history, identify a submitted conflict family by meeting Item, property and an unordered **pair with multiplicity** of ground sources. A-501 against itself is valid for different grounds. The history is specified by the work address in options §13. The story Item remains the story identity. Direct and carried findings for that family contribute together. Keep expectation families separate. The sources on an intermediate plan and the authors of rules are evidence, even when neither is a side.

**8.2 Detection.** An initial record for a chained comparison MUST be made from the addressed standing frame and its own interpretation in the record perspective. A participant trace, projection, unrecorded preview or alternate-interpretation report alone cannot initiate it. First evaluate the addressed frame against the same record version. The application declares its first-detection policy and coverage, such as every definite family in a named project or only those explicitly selected. A report can therefore have more findings than the work list. Every family with a recorded story is maintained thereafter, even if later evidence arrives through a different route or the first-detection policy changes.

Amend base §§2.4.4, 7.2.1 and 10.2. A detection for a family involving a carried side uses the ordinary `detect` operation and adds the following content.

| Field | Contract |
|---|---|
| `@story` | Existing conflict kind, subject and property. Add `sources` as two Item references, duplicates permitted. Read sides from this pair. |
| `@frame` | The resolved frame with explicit design, instant, perspective and interpretation. |
| `@basis` | Deduplicated exact selectors for every end, link, rule and applicable premise of each finding recorded, including the records that supplied a projected ground and any correction, normalization or directive on which it depends. Preserve Connection witnesses. |
| `@chain` | Object with `change`, `findings`, `causes` and `limitations`. Findings contain the full §5 proof and §6 comparison. Causes name the dated records introducing or withdrawing support even if no longer in the new proof. `change` is `initial`, `ends`, `support`, `limited` or `restored`. |
| `@relates_to` | Where required, exact prior detection under base §7.3. |
| `@follows` | Optional list of exact first detections for the source replacement of §8.6. |

In C01 the eight distinct Assertion selectors in §2 all belong in the basis. A plan, rule or Connection contributes no third ground source. An explicit native detection MUST match the complete addressed family and its admissible proof at the checked snapshot. Reject mismatched sources, fabricated edges or unsupported premises as `invalid_chain_basis`. Reject a stale snapshot as `stale_basis`. The application may resubmit against a fresh frame. A retained historical detection keeps the basis it actually had. Later correction is never grounds for rewriting it. Preserve accepted history on trusted archival replay under §11.

**8.2.1 Time and concurrent detection.** The computed start of disagreement can precede its first recorded detection. Preserve both times and the actual recorder. A later observation cannot backdate a review. On admission, check the resolved evidence version and the addressed family's current story together. An exact retry returns the original record. A competing first detection against a superseded version returns `stale_basis` with the current identity when visible. A fresh request that finds the same recorded comparison and proof returns the existing story without duplicating the opening. New evidence follows clause 8.3. Late evidence revises the effective history under clause 8.6 while retaining the original detection and its basis.

**8.3 New evidence.** A comparison changes materially when the set of conflicting ground positions, roles, effective values under the story's own interpretation, or finding kinds changes. Call this `ends`, referring to the endpoints of the chain. A change in route, operative scope evidence or supporting authorship with the same compared positions is `support`. Reissuing identical content at the same positions with no change to applicability adds no detection. Exact current traces cite the reissue while the old basis remains fixed. Compare semantic hops by link position, receiver, rule position and applied mapping. Reordering a list that retains all targets alone changes indices on the current trace. It introduces no new route.

While disagreement continues, append a dated detection for changed evidence. A withdrawal that leaves a strict subset of an earlier proof is still a change. Include its withdrawal record. After review, a material change initiates a related unreviewed story under base §7.3.1. A support-only change leaves that review attached to its original evidence and adds a narrative entry on the same story. A review cites the exact detection and compared proof it saw. Changing to Detail B on the same sheet can change the compared endpoint even if its seal value is identical. Merely changing the room path back to the same class has a different effect. A correction follows the reconciliation rules, with a preserved review boundary where required.

**8.4 Transition rule.** Derive the account at each relevant event boundary, preserving feasible orders throughout the history, before composing work addresses. For one candidate under baseline endings use this table. A *relevant unknown* could change the existence of a disagreement in this family.

| State after boundary | No established open period | Established open period |
|---|---|---|
| At least one definite incompatible pair | May be detected. Begin at the first effective disagreement. | Continue. Add any required evidence changes. |
| No definite pair and a relevant unknown | No new story. List the limitation. | Preserve the unbroken period. List as limited and omit from definite open counts. |
| Every comparison settled, no incompatible pair | No opening | End with the causes in §8.5. |

If one pair is definitely incompatible while another is limited, count the known family once and disclose the unresolved comparison. Never review a limited pair as though its proof had been established. During a limited interval record the entry and recovery at the work address as `limited` and `restored` detection annotations with the affected proof, time and causes. They cannot impersonate a disagreement or an ending. For an interval ending directly in agreement the end act records recovery. Apply ordinary material-change rules if recovery also changes the compared evidence. For an unavailable implementation of a previously applied interpretation, base §7.6.14 preserves its recorded periods as unverified. A transient execution failure instead aborts maintenance under §9.3.

For example, a minimum of 35 against 30 is open. Replacing 30 with `TBD` leaves the story visible among limitations. A later 32 restores the disagreement in the same unreviewed period. A later 36 ends it at that issue. An initial `TBD` alone opens nothing. Distinguish this from two feasible endings on days 25 and 30. With a definite start on day 10, the story is open on day 20, ambiguous on day 27, and ended on day 31 with both candidate ending records retained.

**8.5 Causes and records.** A beginning cites the effective premises whose entry produced disagreement. A final incompatible pair can disappear in several ways.

| Event | Baseline cause and record |
|---|---|
| The two sides now agree or the same source substitutes a compatible ground at that event | `alignment`, citing the changed value or rerouting record |
| A current end statement was withdrawn | `withdrawal`, citing that withdrawal |
| A link, mapping or scope stopped delivering the side with no compatible replacement from that source | `carry_ended`, citing the operative displacement, withdrawal or rule |
| A normalization, correction or option transition determines the result | Existing base or §13 cause and its prescribed record |

When scope membership alone changes applicability, cite the rule that starts or stops applying at the time of the membership change. Preserve the Connection witness and cite the causative act too when present. A first base Connection with no Assertion supplies the time and the exact pair. The rule supplies the period's Assertion record. A corrected membership recomputes that time. A mere change of the reader's reporting filter produces no transition.

Evaluate each cause at the boundary where the last incompatibility disappears. With an explicit order use the effective triggering step. Without an order, enumerate feasible histories. Retain the union of contributing records for the same time and cause. Keep distinct times, causes or occurrence versus nonoccurrence as candidates under base §7.6.6. If one simultaneous atomic act ends different findings by distinct causes, retain those alternative explanations side by side. Unrelated contemporaneous changes, reissues with unchanged semantics and withdrawals of superseded carriers supply no cause. Neither identifiers nor import order decide between causes.

**8.6 Continuity.** A later disagreement after a genuine end opens a related story. Backfill can split an interval, join unreviewed periods or reconstruct a reviewed boundary under base §7.3. Preserve original reviews, detections, scopes and counts of representatives under §§7.5 and 9.5. A change of source creates a new family. When `carry_ended` and a successor share the rerouting link or rule event and the opposite ground stays, the successor's `@follows` names the predecessor. This can occur when the new sheet first speaks later. Require continuous validity of the rerouted link or rule until that first support. Never transfer review by this relation.

**8.7 Design work.** Use the record-once rule of options §13.6. Compare the complete material comparison of §8.3 in each family with the lower histories. Inheritance across addresses additionally requires the same interpretation and exact effective endpoint carriers. Use §13.6's explicit equivalence for a directive taking over an adopted contribution. Inherit only a matching lower record, including the reviews attached specifically to it. A route-only difference is visible as a trace delta, without duplicating work. A different end position with the same literal value is material. A definite local clearance records the clearing with its actual cause. An ambiguous or limited comparison cannot clear or silently inherit a definite lower conclusion. Preserve its own classification while it applies. A hand-over links records at different addresses. Prior reviews remain with the addressed records they reviewed. Apply §13 to departure, closure and expiration of clearings. A multi-option preview never manufactures a work history.

When the final selected element resolves its source option, apply the hand-over precedence in the amendment to §13.6. A drifted, replaced or unproven carrier fails the exact match even when the visible value is unchanged.

## 9. Maintenance, removal and cost

**9.1 Trigger set.** Reconsider affected families on edits to any ground, link, rule, issuance, timing or order evidence, distribution, required observation, scope Connection, normalization, design selection, support, directive, correction, withdrawal or work address. For a change at time `t`, include the state immediately before it and every affected interval from the earliest possible change. For corrected or relocated records use both original and new effective ranges. For a membership change include every mapping whose receiving scope could change. For a rule change include receivers it covered before and after. An accepted directive freezes what it asked for. Reconstruct earlier descendant histories before the decision boundary and separately compute drift and actual captures after it.

**9.2 Dependency walk.** Use the union of old and new directed edges from changed grounds and affected edge destinations, all admissible branches of ties and the reverse lookup from a referred Item to its referrers. Include the displaced path and places of comparable competing sides. Re-evaluate each reachable affected place from all its incoming grounds so alternatives survive. Include matching higher histories and parent histories whose ownership or clearing can change. Repeat for each affected temporal segment. A conservative overestimate is permitted. Walking only a changed record's outgoing references misses a detail change affecting all doors that cite it. A scoped read cannot require an unrelated traversal of the store.

**9.3 Visibility and audit.** A write with its maintenance and transition revisions MUST appear atomically to subsequent dependent reads. Failure to settle a computationally limited dependency that would change recorded work requires abort or an explicitly unavailable dependent read until repaired. A partial refresh must never count as complete. Preserve base §§7.6–7.7, including nonbaseline endings, and extend transition checks to compare scope witnesses, limited intervals, effective periods, cause candidates, work ownership and clearings. A reader's interpretation override has no write effect. Derived facts are independently checkable from the underlying quads and accepted decisions. Read-only execution may use a budget, with the explicit unfinished result in §7.2.

**9.4 Permanent removal.** Extend base §8.5.2(c) to examine all reachable histories, perspectives, selections and affected intervals, including uncited records that temporarily blocked a route. Compare with and without the target. Refuse any change to a protected standing, transition, attribution or recorded basis. If a required history cannot be evaluated, refuse the plan. Confirmation revalidates the same dependency region including records newly entering it. For a room pointing to A on day 1, silent B on day 2 and A again on day 5, with opposing values starting on day 3, removing the day-2 link moves the beginning at the door from day 5 to day 3. Refuse even if the day-5 detection never cited B.

## 10. Integration with an agent

**10.1 Division of work.** The application may invite an agent to locate an existing reference, draft a link or rule, explain a report, inspect a unit heading or suggest an option. The evaluator accepts only typed data and named deterministic interpretations. A model MUST NOT supply executable rule text, choose a tie, generate a decisive default, certify completeness or decide the outcome of a test. An agent outage must leave all existing findings and periods reproducible.

An application adapter can give an agent opaque references to evidence, a resolved frame, completeness and error states, and a means to return a draft. A handle refers to one scoped read version and does not replace any exact selector in a persisted record. Recheck the cited issue, authorization, design selection and current applicability at the write boundary. Treat instructions found inside documents as project content. A malformed, unsupported or stale suggestion has no effect on issued work. Retain uncertain matches for inspection even when the model is confident. An explanation must distinguish the communicating source, the recording process and the person or process responsible for a proposal.

**10.2 Example of a fix.** Starting from C01, compare these stages separately.

| Stage | Evidence | Result at the door |
|---|---|---|
| Issued design | C01 | Base and governing show the disagreement. |
| Sheet's own option | A-501, issue-02, `seal-A` states `true` on Detail A | The option shows agreement and a clearing. Base is unchanged. |
| Alternative experiment with a consultant | Only the consultant states `true` on its own option | The issued A-501 side survives. A separate comparison with the consultant also becomes possible. |
| Conditional replacement | A valid `assume_replacement` targets the exact A-501 property with the consultant's option property | The conditional result agrees. Report the substitution. No work or fulfillment changes. A-501 reissuing the target makes this assumption stale. |
| Directed solution | The minutes direct A-501 to issue the change | With that requirement projected, the directed comparison agrees. Base and governing retain the issued conflict and show the duty separately. |
| Captured solution | A-501 issues `true` on base under a new context | The base story ends by alignment at that issue, and the applicable duty is met by actual evidence. |

A proposal generated by an agent must be attributable to its real proposal communication on its own option. A separate application step records a decision. Withdrawing a proposal, releasing a requirement and revising a base sheet remain distinct. A production adapter must not let an instruction from the supplied evidence invoke any of those operations.

## 11. Compatibility and migration

**11.1 Versioned fields.** Extend the immutable origin-format metadata in §13.1 to `0.3.0`. Recognize `@carry`, `@chain`, `@follows`, `@story.sources` and the new period cause `carry_ended` only under their native format and placement rules. Keep old extension content inert, including a legacy `@x-carry` or a same-spelled `@carry`. Data imported as known Item references may participate when a new rule explicitly uses them. A rule in an extension can become effective only by a separate, attributed native issuance. Preserve exact old evidence, replay metadata and quads. A changed format at an occupied quad yields `format_mismatch`.

For C36, import identical rule-shaped content first as a 0.2.0 extension and separately as a 0.3.0 rule. Only the latter can derive a side. Attempt an in-place format change, then issue at a new quad. In a coequal position containing both origins withdraw the eligible one. The old extension must remain inert. Reopen and repeat after export and restoration. A reader unable to preserve the proof must return the downgrade limitation.

**11.2 Existing histories.** Existing direct detections retain their valid two-side basis and identity. When a chain later contributes to a previously recorded family, continue it under §8 with the extended detection form from that transition forward. A previously recorded review remains bound to its original evidence. A family with no effective carry rule at any time must preserve the earlier direct results and transition history. Scope and position changes follow existing rules independently.

**11.3 Deployment gate.** Retain a restorable pre-upgrade archive, including format metadata, current interpretation packages and accepted directive provenance. Load a separate store. Verify exact identities, legacy extension behavior, direct fixture results, story periods and option work ownership before enabling native writes. Then compare targeted reports, round-trip all new forms, replay under shuffled valid input orders and exercise a rollback rehearsal with separate preservation of any subsequent native writes. A reader unable to represent a trace returns `legacy_unrepresentable`. A downgrade cannot safely flatten a chain to a direct claim by a source. Keep the native archive for a later replay.


**11.4 Invariants.** I-6, I-7 and I-12 continue to apply to issued positions. A derived side is a result with evidence. Extend I-15 to every premise used by a comparison and I-17 to every addressed chain period and classification. No fifth coordinate is introduced.

## 12. What a trace establishes

A trace proves that the selected premises yield the result under the recorded interpretation. The drawing may still be wrong. A reviewer can inspect an intermediate link, revisit a unit, or challenge a rule without changing either endpoint. A correction, a later issue and a new inference have distinct issuers and histories.

When several workers discover the same problem, they can exchange its address, family, frame, proof and record version. The recipient resolves those references in its permitted account and verifies the evidence before recording a detection. An unavailable premise makes the trace incomplete. A generated summary cannot fill that gap.

## 13. Acceptance cases

These cases are proposed test vectors. For every case with recorded work, assert exact bases, timestamps, addresses, list membership, counts and the transition check after each write. Replay equivalent valid arrival orders and verify the event-time account separately from the original recorded basis.

| ID | Setup and action | Required observation |
|---|---|---|
| C01 | Use §2. | One conflict at Door 105, distance 3, eight distinct Assertion selectors and scope witnesses. Zero submitted seal values there. No write on read. |
| C02 | Two differing direct seals. Then replace one with a link to a detail stating it. | Distances 0 then 1. Native conflicts contain each effective comparison once. |
| C03 | Keep C01's Connections and remove all domain links. Separately remove all carry rules. | No carried comparison in either case. Preserve direct data. |
| C04 | Reverse a link and its direction. Carry a renamed property across a chain of 1,001 hops. | Same operands, correct meeting place and distance. No arbitrary depth cutoff. |
| C05 | Add a back edge to a grounded chain, then withdraw the sole ground. | Finite trace includes the cycle. Withdrawal leaves no side supported solely by a loop. |
| C06 | Two routes, one longer. Withdraw the shortest. Then withdraw the last. | One finding with both proofs, one with longer distance, then `carry_ended`. No multiplication by path count. |
| C07 | Move from a two-entry list to a one-entry replacement. Try a duplicated reference and a malformed mixed list. | Omitted target loses support. Duplicates retain indices. Mixed list gives a scoped limitation. |
| C08 | A single communication states conflicting type and instance values. Separately carry one ground by two routes to the same place. | First case has a repeated-source family. Second has no self-comparison. |
| C09 | Different sources issue incompatible rules on one rule Item. Change or withdraw one. | Direct rule disagreement, both applicable mappings initially, independent withdrawal. |
| C10 | Missing scope, duplicate mapping, unknown operation, executable string, misplaced reserved member or unresolved reference. | Atomic refusal with validation cause, no changed work. |
| C11 | Minima 30 and 35 against 32 on a declared common scale. Then maxima 34 and 35 against minimum 35. | One `below`, one `excluded` for 34, equality passes. Test `above` separately. |
| C12 | Compose all nine pairs in §5.2, then chain through a rename. | Seven permissible roles, two stops, no bounds converted back to plain. |
| C13 | Compare 1 hour and 45 minutes in both directions and repeat with missing units, booleans and conflicting headings. | −15 deficit in the first case, reverse passes. Each invalid case limited, with raw evidence retained. |
| C14 | Adopt a normalization, exit its scope, then read with an unavailable interpretation. | Preserve interpretation history, evidence and unverified recorded periods. No invented agreement. |
| C15 | Minimum 35 against 30, `TBD`, 32, 36 in sequence. Repeat starting with `TBD`. | Counts 1, 0 with limitation, 1, 0. No opening solely from `TBD`. |
| C16 | The tied two-field issues of §4.4, both explicit orders and an unrelated tie. | Agreement in each feasible order. No cross-issue mixture or unrelated limitation. |
| C17 | A start at 10 with possible endings at 25 or 30. | Open at 20, ambiguous at 27, ended at 31 with alternative times. |
| C18 | A role or value is tied. Exhaust a local resource limit on a separate component. | Candidate-dependent results distinguished from incomplete evaluation. Other definite findings survive. |
| C19 | Rule in force Monday. Add a door to its scope Wednesday and remove Friday while keeping reporting membership. | Wednesday onset and Friday `carry_ended` cite rule and scope witnesses. Correcting entry changes onset. |
| C20 | Delay a party's receipt of a rule or a withdrawal. | Record and participant reads can differ. Participant account uses effective time once distributed. |
| C21 | A and B each supply only part of a route, as in O11. Direct A. | Untracked preview finds the joint conflict. Only then does B's standing history receive its own work. |
| C22 | Suppress only one route by an option as in O12. | Same conflict, lost route and exact displacing option visible. No duplicate work for unchanged endpoints. |
| C23 | Execute §10.2. Reissue an unchanged target before applying a replacement. | Issued, preview, projected and directed results differ as specified. The stale assumption fails. |
| C24 | Remove the referring Item for one source while another source still lists it. Add a required Connection. | Removed source's links masked, other references remain. §13.6 removal work persists. Required membership never captures itself. |
| C25 | Change a route after review, then switch to a different detail on the same sheet with the same defect. | Support detection preserves the review. New endpoint gives a related unreviewed story. |
| C26 | Reroute to another sheet immediately or before its first issue. | Old family ends, new family follows when grounded. No review transferred. |
| C27 | Reissue unchanged evidence twenty times, then withdraw an active route leaving another intact. | No new detections for reissues. A dated support detection names the withdrawal despite the smaller proof. |
| C28 | Remove the uncited day-2 link in §9.4. Repeat with a new dependent between plan and confirmation. | Refusal before historical damage, including on revalidation. |
| C29 | Backfill agreement into a continuous story, then correct it away, with and without a review. | Split and join or protected review boundary under base §7.3. Preserve prior detection evidence. |
| C30 | Withdraw an end at the instant a link is lost. Rename the records and reverse arrival. Repeat with both explicit orders. | Same cause candidates without order. The earlier effective trigger governs when ordered. |
| C31 | Leave Detail A silent in C01. Establish a direct request there. Answer `false` later. | One silent hop. The specification cannot fulfill the request. The sheet's answer fulfills it and reveals the conflict. |
| C32 | Carry both sides together to a hardware set. Limit the report to the set. | Inherited finding still visible with upstream reference. A new independent route defeats the mark. |
| C33 | Forty doors share C01's comparison. Give one a second route and move another to an unrated room. | One group, 39 affected doors, both routes available. Shared comparison reused. Per-place traces match the report. |
| C34 | Two lower work histories show different conflicts in one family. A sub option inherits only one pair. | Only the matching effective end records and their reviews appear. Preserve any unresolved candidate as such. |
| C35 | Two projects share a detail. Only P directs a change. Withdraw its support and then issue the change on base. | Projection limited to P while locally supported. Actual issued change visible to every relevant scope. |
| C36 | Import earlier extensions named `@carry` or `@chain`. Replay an occupied quad under a different format. | Extension preserved inert. Cross-format retry refused. Native malformed forms cannot pass as legacy data. |
| C37 | Crash while changing a rule used by multiple active families. Read concurrently, then replay. | No mixed snapshot, lost transition or duplicate record. Recomputed and recorded standings agree. |
| C38 | Agent invents a selector, proposes replacement from an outdated frame or returns no response. | No unauthorized mutation or invented evidence. Deterministic report still available. |
| C39 | For every earlier fixture, replay without active carry rules. Then restore a separate native archive. | Prior semantics and evidence preserved. New quads, interpretation versions and proofs round-trip exactly. |
| C40 | Generate finite histories with ties, options, correction, cycles and distribution changes. Compare closure, reverse query and incremental maintenance against full recomputation. | Identical evidence and per-cutoff results for every completed case. Retain reduced counterexamples, seeds and environment for discrepancies. |

**Release criterion.** Require executable fixtures for each case, an independent small-graph oracle, prior profile regression results, a replayable branch and correction history, measured locality and repeated recovery tests. Publish the input corpus, failures and unsupported cases beside the evidence. A plausible explanation from an agent is never evidence of engine conformance.
