export function scheduleLaunchDecision(state, decisionTimeMs, evaluate, graceMs = 50) {
  if (!state || state.decided || typeof evaluate !== "function") return null;
  const decisionDelay = Number.isFinite(Number(decisionTimeMs)) ? Math.max(0, Number(decisionTimeMs)) : 0;
  const graceDelay = Number.isFinite(Number(graceMs)) ? Math.max(0, Number(graceMs)) : 0;
  const timer = setTimeout(() => {
    if (!state.decided) evaluate(state);
  }, decisionDelay + graceDelay);
  return timer;
}
