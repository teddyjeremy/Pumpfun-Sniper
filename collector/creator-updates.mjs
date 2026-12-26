const normalize = (value) => String(value ?? "").toLowerCase().replaceAll("_", "").replaceAll("-", "");

const CREATOR_UPDATE_INSTRUCTIONS = new Map([
  ["setcreator", "set_creator"],
  ["setmetaplexcreator", "set_metaplex_creator"],
  ["adminsetcreator", "admin_set_creator_legacy"],
  ["migratebondingcurvecreator", "migrate_bonding_curve_creator"]
]);

function accountByRole(instruction, role) {
  const accounts = instruction?.decoded?.accounts;
  if (!Array.isArray(accounts)) return null;
  const match = accounts.find((account) => normalize(account?.name) === role);
  return match?.pubkey ?? null;
}

export function creatorUpdateObservation(instruction, context) {
  const name = normalize(instruction?.instructionName);
  const updateType = CREATOR_UPDATE_INSTRUCTIONS.get(name);
  if (!updateType) return null;

  const args = instruction?.decoded?.args ?? {};
  const mint = args.mint ?? args.baseMint ?? args.base_mint ?? accountByRole(instruction, "mint");
  const oldCreator = args.oldCreator ?? args.old_creator ?? null;
  const newCreator = args.newCreator ?? args.new_creator ?? args.creator ?? args.coinCreator ?? args.coin_creator ?? null;
  const hasExplicitNewCreator = typeof newCreator === "string" && newCreator.length > 0;

  return {
    type: "creator_update_instruction_observed",
    signature: context.signature,
    slot: context.slot ?? null,
    notification_received_at: context.receivedAt ?? null,
    transaction_status: context.transactionStatus ?? "unknown",
    instruction_name: instruction.instructionName ?? null,
    instruction_index: instruction.instructionIndex ?? null,
    inner_instruction_index: instruction.innerInstructionIndex ?? null,
    creator_update_type: updateType,
    mint: mint ?? null,
    old_creator: oldCreator,
    new_creator: hasExplicitNewCreator ? newCreator : null,
    new_creator_source: hasExplicitNewCreator ? "decoded_instruction_argument" : "not_present_in_instruction_arguments",
    has_explicit_new_creator_argument: hasExplicitNewCreator,
    requires_followup_trade_confirmation: true,
    decoded_args: args,
    evidence_scope: "instruction observation only; do not apply a canonical creator-state transition without successful transaction status and follow-up TradeEvent or decoded event confirmation"
  };
}
