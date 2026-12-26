#!/usr/bin/env python3
"""Merge historical Pumpfun TradeEvent backfills without changing the original archive."""
import argparse
import json
from pathlib import Path


def event_key(row):
    return (
        row.get("mint"), row.get("signature"), row.get("is_buy"),
        str(row.get("sol_amount")), str(row.get("token_amount")),
        str(row.get("virtual_sol_reserves")), str(row.get("virtual_token_reserves")),
    )


def load_jsonl(path):
    rows=[]
    with open(path,encoding="utf-8") as handle:
        for line_no,line in enumerate(handle,1):
            if line.strip():
                row=json.loads(line)
                row["_merge_source_line"]=line_no
                rows.append(row)
    return rows


def merge_trade_events(raw_path, recovered_paths, output_path, recovered_output_path, summary_path):
    combined=[]
    by_key={}
    recovered_unique=[]
    duplicates=0
    enriched_fields=0
    source_counts={}
    for source_index,path in enumerate([raw_path,*recovered_paths]):
        rows=load_jsonl(path)
        source_counts[str(path)]=len(rows)
        for row in rows:
            row.pop("_merge_source_line",None)
            key=event_key(row)
            existing=by_key.get(key)
            if existing is None:
                by_key[key]=row
                combined.append(row)
                if source_index>0:
                    recovered_unique.append(row)
                continue
            duplicates+=1
            for field,value in row.items():
                if existing.get(field) is None and value is not None:
                    existing[field]=value
                    enriched_fields+=1
    output_path=Path(output_path)
    recovered_output_path=Path(recovered_output_path)
    summary_path=Path(summary_path)
    output_path.parent.mkdir(parents=True,exist_ok=True)
    recovered_output_path.parent.mkdir(parents=True,exist_ok=True)
    summary_path.parent.mkdir(parents=True,exist_ok=True)
    with open(output_path,"w",encoding="utf-8") as handle:
        for row in combined:
            handle.write(json.dumps(row,separators=(",",":"))+"\n")
    with open(recovered_output_path,"w",encoding="utf-8") as handle:
        for row in recovered_unique:
            handle.write(json.dumps(row,separators=(",",":"))+"\n")
    summary={
        "source_row_counts":source_counts,
        "original_rows":source_counts[str(raw_path)],
        "combined_rows":len(combined),
        "recovered_unique_rows":len(recovered_unique),
        "duplicate_rows_merged":duplicates,
        "metadata_fields_enriched":enriched_fields,
        "deduplication_key":["mint","signature","is_buy","sol_amount","token_amount","virtual_sol_reserves","virtual_token_reserves"],
        "notes":[
            "Original archive is read-only and remains a separate source file.",
            "Original rows keep their relative order; unique recovered rows are appended in supplied artifact order.",
            "Duplicate events enrich missing metadata only; existing non-null values are not overwritten.",
            "No timestamps or transaction ordering fields are invented."
        ]
    }
    summary_path.write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    return summary


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--raw",required=True)
    parser.add_argument("--recovered",action="append",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--recovered-output",required=True)
    parser.add_argument("--summary",required=True)
    args=parser.parse_args()
    print(json.dumps(merge_trade_events(
        args.raw,args.recovered, args.output,args.recovered_output,args.summary
    ),indent=2))


if __name__=="__main__":
    main()
