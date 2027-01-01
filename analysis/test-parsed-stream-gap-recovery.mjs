import assert from "node:assert/strict";
import {
  PROGRAMS, collectGapRanges, scanGapProgram, recoverGapRanges,
} from "./parsed-stream-gap-recovery.mjs";

const gapEvents = [
  { type: "parsed_stream_gap_bounds", gap_id: 1, backfill_slot_gte: 100, backfill_slot_lte: 105, status: "backfill_required" },
  { type: "parsed_stream_gap_unbounded_at_shutdown", gap_id: 2 },
  { type: "parsed_stream_gap_bounds", gap_id: 3, backfill_slot_gte: null, backfill_slot_lte: 110, status: "unknown_invalid_or_missing_slot_bounds" },
];
const collected = collectGapRanges(gapEvents);
assert.equal(collected.ranges.length, 1);
assert.equal(collected.unresolved.length, 2);

function parsedItem(signature, slot, programId = PROGRAMS.pumpfun, instructionName = "buy") {
  return {
    signature, parserStatus: "OK",
    parsed: {
      slot, signature,
      instructions: [{ programId, instructionName, instructionIndex: 1, innerInstructionIndex: 0 }],
    },
  };
}
function page({ data = [], stoppedOn = "windowEnd", token = undefined, scannedThrough = 105 } = {}) {
  return {
    data, paginationToken: token,
    scan: { stoppedOn, scannedTransactions: 10, matchedTransactions: data.length, scannedThrough: { slot: scannedThrough }, creditsCharged: 11 },
  };
}
function mockFetch(pages) {
  const calls = [];
  return async (_url, options) => {
    const body = JSON.parse(options.body);
    calls.push(body);
    const next = pages.shift();
    return { ok: true, status: 200, text: async () => JSON.stringify(next) };
  };
}
const gap = { gap_id: 1, start_slot: 100, end_slot: 105 };

{
  const fetchImpl = mockFetch([
    page({ data: [parsedItem("sig-a", 101)], stoppedOn: "budget", token: "105:1", scannedThrough: 103 }),
    page({ data: [parsedItem("sig-b", 105)], stoppedOn: "windowEnd", scannedThrough: 105 }),
  ]);
  const result = await scanGapProgram({ apiKey: "test", gap, programId: PROGRAMS.pumpfun, fetchImpl, sleep: async () => {} });
  assert.equal(result.complete, true);
  assert.equal(result.results.length, 2);
  assert.equal(result.pages, 2);
  assert.deepEqual(JSON.parse(JSON.stringify(result.page_summaries)).map(x => x.stopped_on), ["budget", "windowEnd"]);
}

{
  const fetchImpl = mockFetch([page({ data: [parsedItem("sig-c", 101)], stoppedOn: "windowEnd", scannedThrough: 105 })]);
  const result = await scanGapProgram({ apiKey: "test", gap, programId: PROGRAMS.pumpfun, fetchImpl, sleep: async () => {} });
  assert.equal(result.complete, true);
  assert.equal(result.results[0].parsed.slot, 101);
}

{
  const fetchImpl = mockFetch([page({ data: [parsedItem("sig-d", 101)], stoppedOn: "budget", token: undefined, scannedThrough: 103 })]);
  await assert.rejects(() => scanGapProgram({ apiKey: "test", gap, programId: PROGRAMS.pumpfun, fetchImpl, sleep: async () => {} }), /without_terminal_window_end/);
}

{
  const fetchImpl = mockFetch([page({ data: [parsedItem("sig-e", 99)], stoppedOn: "windowEnd", scannedThrough: 105 })]);
  const result = await scanGapProgram({ apiKey: "test", gap, programId: PROGRAMS.pumpfun, fetchImpl, sleep: async () => {} });
  assert.equal(result.local_filter_mismatches, 1);
  assert.equal(result.complete, false);
}

{
  const fetchImpl = mockFetch([page({ data: [{ signature: "sig-f", parserStatus: "ERROR", parserError: { code: "decode_error" } }], stoppedOn: "windowEnd", scannedThrough: 105 })]);
  const result = await scanGapProgram({ apiKey: "test", gap, programId: PROGRAMS.pumpfun, fetchImpl, sleep: async () => {} });
  assert.equal(result.parser_errors, 1);
  assert.equal(result.complete, false);
}

{
  const pages = [
    page({ data: [parsedItem("live-sig", 101), parsedItem("recovered-sig", 102)], stoppedOn: "windowEnd", scannedThrough: 105 }),
    page({ data: [], stoppedOn: "windowEnd", scannedThrough: 105 }),
  ];
  const result = await recoverGapRanges({
    apiKeys: ["key-a", "key-b"], gaps: [gap], liveSignatures: new Set(["live-sig"]),
    fetchImpl: mockFetch(pages), sleep: async () => {},
  });
  assert.equal(result.gaps_complete, 1);
  assert.equal(result.stream_coverage_status, "unknown");
  assert.equal(result.signatures_already_present_live, 1);
  assert.equal(result.unique_recovered_signatures, 1);
}

{
  const fetchImpl = mockFetch([page({ data: [], stoppedOn: "windowEnd", scannedThrough: 104 })]);
  const result = await scanGapProgram({ apiKey: "test", gap, programId: PROGRAMS.pumpfun, fetchImpl, sleep: async () => {} });
  assert.equal(result.complete, true);
}

{
  const fetchImpl = mockFetch([{
    data: [], scan: { stoppedOn: "windowEnd", scannedTransactions: 0,
      matchedTransactions: 0, scannedThrough: null, creditsCharged: 10 },
  }]);
  const result = await scanGapProgram({ apiKey: "test", gap, programId: PROGRAMS.pumpfun, fetchImpl, sleep: async () => {} });
  assert.equal(result.complete, true);
  assert.equal(result.scanned_through_slot, null);
}


{
  // Parsed transaction payloads can omit transactionIndex. The recovery adapter
  // performs a second signatures-shape scan only when same-slot ordering needs it.
  const fetchImpl = mockFetch([
    page({ data: [parsedItem("same-slot-a", 101), parsedItem("same-slot-b", 101)], stoppedOn: "windowEnd", scannedThrough: 105 }),
    page({ data: [
      { signature: "same-slot-a", slot: 101, transactionIndex: 7 },
      { signature: "same-slot-b", slot: 101, transactionIndex: 9 },
    ], stoppedOn: "windowEnd", scannedThrough: 105 }),
  ]);
  const result = await scanGapProgram({ apiKey: "test", gap, programId: PROGRAMS.pumpfun, fetchImpl, sleep: async () => {} });
  assert.equal(result.complete, true);
  assert.equal(result.signature_order_enrichment.needed, true);
  assert.equal(result.signature_order_enrichment.complete, true);
  assert.equal(result.results.find(x => x.signature === "same-slot-a").parsed.transactionIndex, 7);
  assert.equal(result.results.find(x => x.signature === "same-slot-b").parsed.transactionIndex, 9);
}
\nconsole.log("Parsed Streams historical gap-recovery tests passed.");
