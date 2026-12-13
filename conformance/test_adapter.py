"""O01 wire checks. No database or option admission is simulated here."""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import unittest

from attedra_ref import adapter as wire
from attedra_ref.errors import WriteError
from attedra_ref.values import is_assertion_ref, iter_refs, parse_json_text, to_json_text

HERE = Path(__file__).resolve().parent
TRIPLE = {"item": "door", "context": "issue", "source": "sheet"}
REF = {"@ref": "assertion", **TRIPLE}


def _record_inputs(steps):
    """Flatten the three record forms. Removal plans and reads carry no records."""
    for step in steps:
        if step["op"] not in {"items", "item", "assert", "connect"}:
            continue
        for row in step.get("items", [step]):
            yield ({k: v for k, v in row.items() if k not in {"op", "expect", "expect_error"}},
                   step.get("expect_error"))


class AdapterTests(unittest.TestCase):
    def test_all_legacy_wire_inputs(self):
        fixtures = sorted((HERE / "fixtures").glob("T*.json"))
        self.assertGreaterEqual(len(fixtures), 421)
        for path in fixtures:
            data = json.loads(path.read_text(), parse_float=Decimal)
            for number, (row, error) in enumerate(_record_inputs(data["steps"]), 1):
                with self.subTest(fixture=path.stem, record=number):
                    # These raw failures must reach the exact parser intact.
                    if error in {"duplicate_key", "number_out_of_range"}:
                        with self.assertRaises(WriteError) as raised:
                            wire.from_legacy(row)
                        self.assertEqual(error, raised.exception.code)
                        continue
                    try:
                        upgraded = wire.from_legacy(row)
                    except WriteError as failure:
                        self.assertEqual(error, failure.code)
                        continue
                    # Other negative fixtures may be wire-valid. Their semantic
                    # rejection is checked separately by the PostgreSQL suite.
                    expected = deepcopy(row)
                    for field in ("values", "definition"):
                        raw = field + "_json"
                        if raw in expected:
                            expected[field] = json.loads(expected.pop(raw), parse_float=Decimal)
                            self.assertIsInstance(expected[field], dict)
                    self.assertEqual(wire.LEGACY, upgraded["origin_format"])
                    if "values" in expected:
                        self.assertIsNone(upgraded["option"])
                    for ref in iter_refs(upgraded):
                        if is_assertion_ref(ref):
                            self.assertIsNone(ref["option"])
                    restored = wire.import_record(wire.export_record(upgraded))
                    projected = wire.to_legacy(restored)["record"]
                    self.assertEqual(to_json_text(expected), to_json_text(projected))

    def test_same_triple_three_lines(self):
        rows = [wire.from_native({**TRIPLE, "option": option, "values": {"finish": finish}})
                for option, finish in [(None, "paint"), ("A", "stain"), ("B", "oak")]]
        index = {wire.quad(row): row for row in rows}
        self.assertEqual(3, len(index))
        self.assertEqual("distinct", wire.replay_status(rows[0], rows[1]))
        self.assertEqual("paint", index[wire.quad(wire.from_legacy_ref(REF))]["values"]["finish"])
        for row in rows[1:]:
            restored = wire.import_record(wire.export_record(row))
            self.assertEqual(row, restored)
            self.assertEqual("legacy_unrepresentable", wire.to_legacy(restored)["limitation"])

    def test_recursive_references_and_support(self):
        target = {**REF, "property": "finish", "support": {**REF, "context": "expected"}}
        fields = {"@after": REF, "@targets": [target], "@basis": [REF],
                  "@corrected": {"@period": {"record": [REF]}},
                  "@frame": {"normalization": {"ambiguous": [REF]}},
                  "@x-evidence": [{"link": REF, "option": "opaque", "text": "door|issue|sheet"}]}
        for row in ({"id": "x", "kind": "item", "definition": fields}, {**TRIPLE, "values": fields}):
            original = deepcopy(row)
            upgraded = wire.from_legacy(row)
            self.assertEqual(original, row)
            self.assertEqual({("door", "issue", "sheet", None), ("door", "expected", "sheet", None)},
                             wire.dependencies(upgraded))
            self.assertEqual(original, wire.to_legacy(upgraded)["record"])
            self.assertNotIn("option", REF)

    def test_native_coordinates_are_mandatory(self):
        for row in ({**TRIPLE, "values": {}},
                    {**TRIPLE, "option": None, "values": {"@frame": {"design": {"mode": "base"},
                                                                       "normalization": {"ambiguous": [REF]}}}},
                    {**TRIPLE, "option": None, "values": {"@targets": [{**REF, "option": None, "support": REF}]}},
                    {"id": "x", "kind": "item", "definition": {"x": [REF]}}):
            with self.assertRaises(WriteError) as raised:
                wire.from_native(row)
            self.assertEqual("missing_option", raised.exception.code)
        for option in (["A", "B"], "", False, {"id": "A"}):
            with self.assertRaises(WriteError):
                wire.from_native({**TRIPLE, "option": option, "values": {}})
        with self.assertRaises(WriteError):
            wire.from_legacy_ref({**REF, "option": "A"})
        with self.assertRaises(WriteError):
            wire.from_native_ref({**REF, "option": None, "support": REF})
        with self.assertRaises(WriteError):
            wire.from_native({**TRIPLE, "option": "A", "values": {"@distribution": []}})

    def test_reject_malformed_record_identity_and_non_json_containers(self):
        for row in ({"id": ["door"], "kind": "item"},
                    {"from": "door", "to": {"id": "floor"}},
                    {"id": "door", "kind": "item", "from": "floor", "to": "door"},
                    {**TRIPLE, "values": {}, "id": "door", "kind": "item"},
                    {**TRIPLE, "values": {"links": (REF,)}},
                    {**TRIPLE, "values": {"links": {1: "not a JSON key"}}}):
            with self.subTest(record=row):
                with self.assertRaises(WriteError) as rejected:
                    wire.from_legacy(row)
                self.assertEqual("10.2.4", rejected.exception.code)
        # A tuple would bypass nested reference discovery before archive export.
        with self.assertRaises(WriteError):
            wire.from_native({**TRIPLE, "option": None, "values": {"links": (REF,)}})

    def test_base_and_option_frames(self):
        def reviewed(frame):
            return wire.from_native({**TRIPLE, "context": "decision", "option": None,
                                     "values": {"@action": "review", "@frame": frame,
                                                "@basis": [{**REF, "option": None}]}})
        with self.assertRaises(WriteError) as raised:
            reviewed({"cutoff": "now"})
        self.assertEqual("missing_design", raised.exception.code)
        base = wire.from_native({**TRIPLE, "option": None, "values": {"finish": "paint"}})
        index = {wire.quad(base): base}
        record = reviewed({"cutoff": "now", "design": {"mode": "base"}})
        result = wire.to_legacy(record, index=index)["record"]["values"]
        self.assertEqual({"cutoff": "now"}, result["@frame"])
        self.assertEqual([REF], result["@basis"])
        option = reviewed({"cutoff": "now", "design": {"mode": "option", "project": "P", "option": "A"}})
        self.assertEqual("legacy_unrepresentable", wire.to_legacy(option, index=index)["limitation"])

    def test_replay_uses_typed_values_and_nested_quad(self):
        def row(value):
            return wire.from_native({**TRIPLE, "option": None, "values": {"finish": value}})
        self.assertEqual("replayed", wire.replay_status(row(""), row(None)))
        self.assertEqual("replayed", wire.replay_status(row(1), row(Decimal("1.0"))))
        self.assertEqual("occupied", wire.replay_status(row(1), row(True)))
        self.assertEqual("occupied", wire.replay_status(row({**REF, "option": "A"}), row({**REF, "option": "B"})))
        self.assertEqual("occupied", wire.replay_status(row({**REF, "option": "A"}),
                                                        row({**REF, "option": "A", "property": "finish"})))

    def test_collision_stays_an_extension_after_archive(self):
        for action in ("direct_option", "retire_option", "connect"):
            source = {**TRIPLE, "values": {"@action": action, "@targets": [],
                                           "@x-option": {"option": "A", "wire": '{"@ref":"assertion"}'}}}
            old = wire.from_legacy(source)
            new = wire.from_native({**source, "option": None})
            self.assertEqual("format_mismatch", wire.replay_status(old, new))
            self.assertEqual("format_mismatch", wire.replay_status(new, old))
            old = wire.import_record(wire.export_record(old))
            self.assertIsNone(wire.control_action(old))
            self.assertEqual({"record": source, "unsupported": True}, wire.to_legacy(old))
            self.assertEqual(action, wire.control_action(new))
            result = wire.to_legacy(new)
            self.assertTrue(result["unsupported"])
            self.assertEqual(action, result["record"]["values"]["@action"])
            self.assertEqual(source["values"], parse_json_text(result["record"]["values"][wire.OPAQUE]))
        with self.assertRaises(WriteError):
            wire.from_native(old)
        with self.assertRaises(WriteError):
            wire.import_record(to_json_text({**old, "option": "A"}))

    def test_directive_example_keeps_reviewed_evidence_opaque(self):
        section = (HERE.parent / "Design_Options.md").read_text().split("## 13.9 ", 1)[1]
        example = section.split("```json", 1)[1].split("```", 1)[0]
        records = [wire.from_native(row) for row in parse_json_text(example)]
        directive = next(row for row in records if wire.control_action(row) == "direct_option")
        index = {wire.quad(row): row for row in records}
        self.assertEqual("legacy_unrepresentable", wire.to_legacy(directive)["limitation"])
        values = wire.to_legacy(directive, index=index)["record"]["values"]
        self.assertEqual("establish", values["@action"])
        self.assertEqual(directive["values"], parse_json_text(values[wire.OPAQUE]))
        self.assertEqual("artifact", values["@basis"][0]["@ref"])
        self.assertEqual([{"@ref": "assertion", "item": "detail-A", "context": "e-accepted-19-nov",
                           "source": "A-501"}], values["@targets"])
        self.assertEqual(values["@targets"], [r for r in iter_refs(values) if is_assertion_ref(r)])

    def test_whole_item_or_unrepresentable_target_blocks_entire_result(self):
        removed = wire.from_native({**TRIPLE, "option": None, "values": None})
        ordinary = wire.from_native({**TRIPLE, "option": None, "context": "value", "values": {"finish": None}})
        index = {wire.quad(row): row for row in (removed, ordinary)}
        targets = [{**REF, "option": None, "context": "value"}, {**REF, "option": None}]
        self.assertEqual({"finish": None}, wire.to_legacy(ordinary)["record"]["values"])
        for action in ("direct_option", "establish", "reaffirm"):
            support = wire.from_native({**TRIPLE, "context": "decision", "option": None,
                                        "values": {"@action": action, "@targets": targets}})
            limited = {"limitation": "legacy_unrepresentable", "records": [targets[1]]}
            self.assertEqual(limited, wire.to_legacy(removed))
            self.assertEqual(limited, wire.to_legacy(support, index=index))
            link = wire.from_native({**TRIPLE, "context": "later", "option": None,
                                     "values": {"link": {"@ref": "assertion", **wire.quad(support)._asdict()}}})
            self.assertEqual(limited, wire.to_legacy(link, index={**index, wire.quad(support): support}))


if __name__ == "__main__":
    unittest.main()
