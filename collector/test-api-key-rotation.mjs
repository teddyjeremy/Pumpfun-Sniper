import assert from "node:assert/strict";
import { parseApiKeys, rotateApiKeyIndex } from "./api-key-rotation.mjs";

assert.deepEqual(parseApiKeys(["alpha", " beta, gamma ", "alpha", "", null]), ["alpha", "beta", "gamma"]);
assert.deepEqual(parseApiKeys(["alpha\nbeta;gamma"]), ["alpha", "beta", "gamma"]);
assert.equal(rotateApiKeyIndex(0, 3), 1);
assert.equal(rotateApiKeyIndex(1, 3), 2);
assert.equal(rotateApiKeyIndex(2, 3), 0);
assert.equal(rotateApiKeyIndex(-1, 3), 0);
assert.throws(() => rotateApiKeyIndex(0, 0), RangeError);
console.log("Helius API key rotation tests passed.");
