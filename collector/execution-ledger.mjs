import fs from "node:fs";
/**
 * Canonical append-only execution event contract.
 *
 * This module validates records emitted by an executor; it does not submit or
 * sign transactions. Only confirmed chain fills may use evidence_class=measured.
 */
export const EXECUTION_EVENT_SCHEMA = "pumpfun-execution-event-v1";
export const EXECUTION_EVENT_TYPES = new Set([
  "decision", "quote", "submit", "confirm", "failure", "retry",
  "partial_fill", "fill", "position_mark", "exit_signal", "exit_quote",
  "exit_submit", "exit_confirm", "exit_failure", "exit_fill", "cancel"
]);

const finiteNonnegative = value => typeof value === "number" && Number.isFinite(value) && value >= 0;
const text = value => typeof value === "string" && value.trim().length > 0;

export function validateExecutionEvent(event) {
  const errors = [];
  if (!event || event.schema_version !== EXECUTION_EVENT_SCHEMA) errors.push("execution_event_schema_invalid");
  if (!text(event?.event_id)) errors.push("event_id_missing");
  if (!text(event?.trade_id)) errors.push("trade_id_missing");
  if (!text(event?.mint)) errors.push("mint_missing");
  if (!EXECUTION_EVENT_TYPES.has(event?.event_type)) errors.push("event_type_invalid");
  if (!text(event?.occurred_at) || !Number.isFinite(Date.parse(event.occurred_at))) errors.push("occurred_at_invalid");
  if (!["measured", "reconstructed", "simulated"].includes(event?.evidence_class)) errors.push("evidence_class_invalid");
  if (event?.slot !== null && event?.slot !== undefined && (!Number.isSafeInteger(event.slot) || event.slot < 0)) errors.push("slot_invalid");
  if (!event?.details || typeof event.details !== "object" || Array.isArray(event.details)) errors.push("details_invalid");

  const d = event?.details ?? {};
  if (["quote", "exit_quote"].includes(event?.event_type)) {
    for (const field of ["quote_source", "quote_asset", "route_id", "quote_id"]) {
      if (!text(d[field])) errors.push("quote_" + field + "_missing");
    }
    for (const field of ["input_amount_raw", "expected_output_amount_raw", "minimum_output_amount_raw"]) {
      if (typeof d[field] !== "string" || !/^(0|[1-9][0-9]*)$/.test(d[field])) errors.push("quote_" + field + "_invalid");
    }
    if (!finiteNonnegative(d.price_impact_bps)) errors.push("quote_price_impact_bps_invalid");
    if (!finiteNonnegative(d.slippage_tolerance_bps)) errors.push("quote_slippage_tolerance_bps_invalid");
    if (!d.fees || typeof d.fees !== "object") errors.push("quote_fee_breakdown_missing");
  }
  if (["submit", "exit_submit"].includes(event?.event_type) && !text(d.signature)) {
    errors.push("submitted_transaction_signature_missing");
  }
  if (["fill", "partial_fill", "exit_fill"].includes(event?.event_type)) {
    if (!text(d.signature)) errors.push("fill_signature_missing");
    for (const field of ["actual_input_amount_raw", "actual_output_amount_raw"]) {
      if (typeof d[field] !== "string" || !/^(0|[1-9][0-9]*)$/.test(d[field])) errors.push("fill_" + field + "_invalid");
    }
    if (!Number.isSafeInteger(d.inclusion_slot) || d.inclusion_slot < 0) errors.push("fill_inclusion_slot_invalid");
    if (event.evidence_class === "measured" && d.confirmation_status !== "confirmed") {
      errors.push("measured_fill_not_confirmed");
    }
  }
  if (["failure", "exit_failure", "retry"].includes(event?.event_type)) {
    if (!text(d.error_code) && !text(d.error_message)) errors.push("failure_reason_missing");
    if (!finiteNonnegative(d.fee_lamports ?? 0)) errors.push("failure_fee_invalid");
  }
  if (event?.event_type === "position_mark" && !text(d.mark_basis)) errors.push("position_mark_basis_missing");
  return errors;
}

export function quoteToFillSlippageBps({ side, quotedPrice, fillPrice }) {
  if (!["buy", "sell"].includes(side) || !finiteNonnegative(quotedPrice)
      || !finiteNonnegative(fillPrice) || quotedPrice === 0) return null;
  const adverse = side === "buy"
    ? (fillPrice - quotedPrice) / quotedPrice
    : (quotedPrice - fillPrice) / quotedPrice;
  return Number((adverse * 10_000).toFixed(6));
}

export function makeExecutionEvent({ eventId, tradeId, mint, eventType, occurredAt,
  slot = null, evidenceClass = "measured", details }) {
  const event = {
    schema_version: EXECUTION_EVENT_SCHEMA,
    event_id: eventId, trade_id: tradeId, mint, event_type: eventType,
    occurred_at: occurredAt, slot, evidence_class: evidenceClass, details
  };
  const errors = validateExecutionEvent(event);
  if (errors.length) throw new Error("invalid_execution_event:" + errors.join(","));
  return event;
}

export function calculateExecutionLatency({ signalAt, submitAt, inclusionAt, confirmationAt }) {
  const parse = value => typeof value === "string" ? Date.parse(value) : NaN;
  const signal = parse(signalAt), submit = parse(submitAt);
  const inclusion = parse(inclusionAt), confirmation = parse(confirmationAt);
  const delta = (a, b) => Number.isFinite(a) && Number.isFinite(b) && b >= a ? b - a : null;
  return {
    signal_to_submit_ms: delta(signal, submit),
    submit_to_inclusion_ms: delta(submit, inclusion),
    inclusion_to_confirmation_ms: delta(inclusion, confirmation),
    signal_to_confirmation_ms: delta(signal, confirmation),
    basis: "observed_executor_wall_clock_timestamps"
  };
}

export function quoteOutputSlippageBps({ quotedOutputRaw, actualOutputRaw }) {
  let quoted, actual;
  try { quoted = BigInt(quotedOutputRaw); actual = BigInt(actualOutputRaw); }
  catch { return null; }
  if (quoted <= 0n || actual < 0n) return null;
  return Number((quoted - actual) * 10000n) / Number(quoted);
}

export function appendExecutionEvent(filePath, event) {
  const errors = validateExecutionEvent(event);
  if (errors.length) throw new Error("invalid_execution_event:" + errors.join(","));
  fs.appendFileSync(filePath, JSON.stringify(event) + "\n", { encoding: "utf8", flag: "a" });
  return event.event_id;
}
