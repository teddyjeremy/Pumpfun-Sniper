import test from "node:test";
import assert from "node:assert/strict";
import {
  assertQuoteAccountOwners, SPL_TOKEN_PROGRAM_ID, TOKEN_2022_PROGRAM_ID,
} from "./account-owners.mjs";

const pump = "PumpProgram111";
const pumpFees = "PumpFees111";
const valid = {
  mintOwner: SPL_TOKEN_PROGRAM_ID, curveOwner: pump, globalOwner: pump,
  feeConfigOwner: pumpFees, pumpProgramId: pump, pumpFeeProgramId: pumpFees,
};

test("accepts legacy SPL Token mint and expected Pump account owners", () => {
  assert.doesNotThrow(() => assertQuoteAccountOwners(valid));
});
test("accepts Token-2022 mint", () => {
  assert.doesNotThrow(() => assertQuoteAccountOwners({
    ...valid, mintOwner: TOKEN_2022_PROGRAM_ID,
  }));
});
test("rejects arbitrary mint owner", () => {
  assert.throws(() => assertQuoteAccountOwners({ ...valid, mintOwner: "Attacker111" }),
    /unsupported_mint_owner_program/);
});
test("rejects bonding curve owned by another program", () => {
  assert.throws(() => assertQuoteAccountOwners({ ...valid, curveOwner: "Attacker111" }),
    /bonding_curve_not_owned_by_pump_program/);
});
test("rejects Global owned by another program", () => {
  assert.throws(() => assertQuoteAccountOwners({ ...valid, globalOwner: "Attacker111" }),
    /global_not_owned_by_pump_program/);
});
test("rejects fee config owned by another program", () => {
  assert.throws(() => assertQuoteAccountOwners({ ...valid, feeConfigOwner: "Attacker111" }),
    /fee_config_not_owned_by_pump_fee_program/);
});
test("allows absent optional fee config account", () => {
  assert.doesNotThrow(() => assertQuoteAccountOwners({ ...valid, feeConfigOwner: null }));
});
