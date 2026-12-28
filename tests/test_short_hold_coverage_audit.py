import json
import tempfile
import unittest
from pathlib import Path

from analysis.short_hold_coverage_audit import audit


class ShortHoldCoverageAuditTests(unittest.TestCase):
    def write_jsonl(self, path, rows):
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def test_disconnected_same_mint_event_is_not_a_valid_deadline_mark(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "trade_events.jsonl"
            chains = root / "reserve_chains.jsonl"
            replay = root / "replay.json"
            # The later trade belongs to the same mint but is not in the entry component.
            self.write_jsonl(raw, [
                {"status":"successful","mayhem_mode":False,"mint":"M","elapsed_ms":2000,"slot":10},
                {"status":"successful","mayhem_mode":False,"mint":"M","elapsed_ms":63000,"slot":20},
            ])
            self.write_jsonl(chains, [{
                "status":"linear","component_id":"M:1","events":[
                    {"input_line":1,"slot":10,"elapsed_ms":2000}
                ]
            }])
            replay.write_text(json.dumps({"trades":[{
                "mint":"M","status":"unresolved","reason":"no_continuous_later_slot_TP_SL_or_time_exit",
                "entry_line":1,"entry_slot":10,"entry_ms":2000
            }]}), encoding="utf-8")
            result = audit(raw, chains, replay, 60000)
            counts = result["coverage_summary"]
            self.assertEqual(counts["entered_unresolved"], 1)
            self.assertEqual(counts["entry_component_missing_deadline_mark"], 1)
            self.assertEqual(counts["same_mint_later_events_disconnected_from_entry_component"], 1)
            self.assertFalse(result["entries"][0]["deadline_mark_in_entry_component"])

    def test_valid_deadline_mark_is_detected_in_entry_component(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw, chains, replay = root/"raw.jsonl", root/"chains.jsonl", root/"replay.json"
            self.write_jsonl(raw, [
                {"status":"successful","mayhem_mode":False,"mint":"M","elapsed_ms":2000,"slot":10},
                {"status":"successful","mayhem_mode":False,"mint":"M","elapsed_ms":63000,"slot":20},
            ])
            self.write_jsonl(chains, [{
                "status":"linear","component_id":"M:1","events":[
                    {"input_line":1,"slot":10,"elapsed_ms":2000},
                    {"input_line":2,"slot":20,"elapsed_ms":63000}
                ]
            }])
            replay.write_text(json.dumps({"trades":[{
                "mint":"M","status":"resolved","exit":"TIME","entry_line":1,
                "entry_slot":10,"entry_ms":2000
            }]}), encoding="utf-8")
            result = audit(raw, chains, replay, 60000)
            self.assertTrue(result["entries"][0]["deadline_mark_in_entry_component"])
            self.assertEqual(result["coverage_summary"]["resolved_TIME"], 1)


if __name__ == "__main__":
    unittest.main()
