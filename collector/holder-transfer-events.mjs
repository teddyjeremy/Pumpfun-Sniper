/**
 * Compact token-transfer observations attached to observed Pump.fun/PumpSwap
 * transactions. These rows can reveal token accounts first seen after the
 * launch-time inventory, but they are NOT a complete SPL transfer history.
 */
export function holderTransferEvents({
  mint, transfers, signature, slot, transactionIndex = null,
  receivedAt, blockTime = null, transactionStatus = "unknown",
  source = "helius_parsed_stream"
}) {
  if (typeof mint !== "string" || !mint || !Array.isArray(transfers)
      || typeof signature !== "string" || !signature) return [];
  const rows = [];
  transfers.forEach((transfer, transferIndex) => {
    if (!transfer || transfer.mint !== mint) return;
    const fromTokenAccount = transfer.fromTokenAccount ?? null;
    const toTokenAccount = transfer.toTokenAccount ?? null;
    const fromUserAccount = transfer.fromUserAccount ?? null;
    const toUserAccount = transfer.toUserAccount ?? null;
    if (![fromTokenAccount, toTokenAccount].some(x => typeof x === "string" && x.length > 0)) return;
    rows.push({
      schema_version: "pumpfun-holder-transfer-observation-v1",
      mint, signature, slot: Number.isSafeInteger(slot) ? slot : null,
      transaction_index: Number.isSafeInteger(transactionIndex) ? transactionIndex : null,
      transfer_index: transferIndex,
      received_at: receivedAt ?? null,
      block_time: blockTime ?? null,
      transaction_status: transactionStatus,
      source,
      from_token_account: fromTokenAccount,
      to_token_account: toTokenAccount,
      from_user_account: fromUserAccount,
      to_user_account: toUserAccount,
      token_amount: transfer.tokenAmount ?? null,
      raw_token_amount: transfer.rawTokenAmount ?? null,
      token_standard: transfer.tokenStandard ?? null,
      transfer_semantics: "provider_decoded_transfer_observed_in_pumpfun_or_pumpswap_matched_transaction; not complete mint history"
    });
  });
  return rows;
}
