export const SPL_TOKEN_PROGRAM_ID = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";
export const TOKEN_2022_PROGRAM_ID = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb";

export function assertQuoteAccountOwners({
  mintOwner, curveOwner, globalOwner, feeConfigOwner,
  pumpProgramId, pumpFeeProgramId,
}) {
  if (![SPL_TOKEN_PROGRAM_ID, TOKEN_2022_PROGRAM_ID].includes(mintOwner)) {
    throw new Error("unsupported_mint_owner_program");
  }
  if (curveOwner !== pumpProgramId) {
    throw new Error("bonding_curve_not_owned_by_pump_program");
  }
  if (globalOwner !== pumpProgramId) {
    throw new Error("global_not_owned_by_pump_program");
  }
  if (feeConfigOwner !== null && feeConfigOwner !== pumpFeeProgramId) {
    throw new Error("fee_config_not_owned_by_pump_fee_program");
  }
}
