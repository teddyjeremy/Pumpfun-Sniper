export function launchCaptureDeadline(state, collectionDeadlineMs, captureMs) {
  if (!state || state.mayhemMode !== false || state.startedAt > collectionDeadlineMs || captureMs === Number.POSITIVE_INFINITY) {
    return null;
  }
  return state.startedAt + Math.max(0, Number(captureMs) || 0);
}

export function sessionTailDeadline(collectionDeadlineMs, latestCaptureDeadlineMs, tailMs = 10000) {
  return Math.max(collectionDeadlineMs, latestCaptureDeadlineMs ?? 0) + Math.max(0, Number(tailMs) || 0);
}

export function withinLaunchCaptureWindow(elapsedMs, captureMs) {
  return elapsedMs >= 0 && elapsedMs <= captureMs;
}
