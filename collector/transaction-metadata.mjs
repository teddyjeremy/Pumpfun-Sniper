// Transaction-level metadata copied onto compact TradeEvents.
// Values are repeated for multiple TradeEvents emitted by one transaction;
// downstream fee accounting must deduplicate by signature.
export function transactionMetadata(value = {}, tx = {}, accountKeys = []) {
  return {
    block_time: tx.blockTime ?? null,
    transaction_index: value.transactionIndex ?? tx.transactionIndex ?? null,
    transaction_fee_lamports: value.fee ?? tx.fee ?? null,
    transaction_fee_payer: value.feePayer ?? tx.feePayer ?? accountKeys[0] ?? null,
    transaction_compute_units_consumed: value.computeUnitsConsumed ?? tx.computeUnitsConsumed ?? null,
    transaction_metadata_scope: "transaction_level_repeated_per_trade_event_deduplicate_by_signature"
  };
}
