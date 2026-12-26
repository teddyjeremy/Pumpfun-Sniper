export const DEFAULT_MAX_HELIUS_EVENTS = 100000;

export function parseMaxHeliusEvents(rawValue) {
  const value = rawValue ?? String(DEFAULT_MAX_HELIUS_EVENTS);
  if (!/^[0-9]+$/.test(String(value))) {
    throw new Error("MAX_HELIUS_EVENTS must be a positive whole number.");
  }
  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed) || parsed <= 0) {
    throw new Error("MAX_HELIUS_EVENTS must be a positive safe integer.");
  }
  return parsed;
}

export function eventCapReached(deliveredEvents, maxEvents) {
  return deliveredEvents >= maxEvents;
}
