/** Module-level latency tracking.
 *
 *  Keeping samples outside React state means we can record on every
 *  WS message (40+/s) without triggering re-renders. Consumers poll
 *  `getAvgLatency()` at whatever cadence they want — TopBar uses 4Hz.
 */

const WINDOW = 100;
const samples: number[] = [];

export function recordLatency(serverTs: number): void {
  const lat = (Date.now() / 1000 - serverTs) * 1000;
  if (!Number.isFinite(lat) || lat < 0) return;
  samples.push(lat);
  if (samples.length > WINDOW) samples.shift();
}

export function getAvgLatency(): number | null {
  if (samples.length === 0) return null;
  let sum = 0;
  for (const s of samples) sum += s;
  return sum / samples.length;
}
