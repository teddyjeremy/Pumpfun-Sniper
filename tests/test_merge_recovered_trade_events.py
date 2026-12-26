import json
import tempfile
import unittest
from pathlib import Path
from analysis.merge_recovered_trade_events import merge_trade_events


class MergeRecoveredTradeEventsTests(unittest.TestCase):
    def write_rows(self,path,rows):
        with open(path,"w",encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row)+"\n")

    def test_merges_unique_events_and_enriches_duplicate_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            raw=root/"raw.jsonl"
            first=root/"first.jsonl"
            second=root/"second.jsonl"
            output=root/"combined.jsonl"
            recovered=root/"recovered.jsonl"
            summary=root/"summary.json"
            base={"mint":"m","signature":"s1","is_buy":True,"sol_amount":"10",
                  "token_amount":"20","virtual_sol_reserves":"110",
                  "virtual_token_reserves":"90","block_time":None}
            enriched=dict(base,block_time=123)
            unique={"mint":"m","signature":"s2","is_buy":False,"sol_amount":"5",
                    "token_amount":"7","virtual_sol_reserves":"105",
                    "virtual_token_reserves":"97"}
            self.write_rows(raw,[base])
            self.write_rows(first,[enriched,unique])
            self.write_rows(second,[dict(unique,transaction_index=4)])
            result=merge_trade_events(raw,[first,second],output,recovered,summary)
            rows=[json.loads(line) for line in output.read_text().splitlines()]
            recovered_rows=[json.loads(line) for line in recovered.read_text().splitlines()]
            self.assertEqual(result["combined_rows"],2)
            self.assertEqual(result["recovered_unique_rows"],1)
            self.assertEqual(result["duplicate_rows_merged"],2)
            self.assertEqual(rows[0]["block_time"],123)
            self.assertEqual(rows[1]["transaction_index"],4)
            self.assertEqual(len(recovered_rows),1)

    def test_original_rows_remain_first_and_unique_order_is_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            raw=root/"raw.jsonl"; rec=root/"rec.jsonl"
            output=root/"out.jsonl"; recovered=root/"rec-out.jsonl"; summary=root/"summary.json"
            self.write_rows(raw,[{"mint":"a","signature":"one"}])
            self.write_rows(rec,[{"mint":"b","signature":"two"},{"mint":"c","signature":"three"}])
            merge_trade_events(raw,[rec],output,recovered,summary)
            rows=[json.loads(line) for line in output.read_text().splitlines()]
            self.assertEqual([r["mint"] for r in rows],["a","b","c"])


if __name__=="__main__":
    unittest.main()
