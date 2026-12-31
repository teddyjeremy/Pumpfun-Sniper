export function parseApiKeys(values) {
  const keys = [];
  for (const value of values ?? []) {
    if (typeof value !== "string") continue;
    for (const candidate of value.split(/[\s,;]+/)) {
      const key = candidate.trim();
      if (key && !keys.includes(key)) keys.push(key);
    }
  }
  return keys;
}

export function rotateApiKeyIndex(currentIndex, keyCount) {
  if (!Number.isInteger(keyCount) || keyCount < 1) throw new RangeError("keyCount must be a positive integer");
  const current = Number.isInteger(currentIndex) ? currentIndex : 0;
  return ((current % keyCount) + keyCount) % keyCount + 1 === keyCount
    ? 0
    : ((current % keyCount) + keyCount) % keyCount + 1;
}
