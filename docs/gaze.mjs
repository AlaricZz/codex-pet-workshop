// The v2 directions start at twelve o'clock and advance clockwise.
// Measure from the sprite rectangle, independent of each character's proportions.
export function pointerDirection(dx, dy, previous) {
  const distance = Math.hypot(dx, dy);
  if (distance <= 6 || (previous === null && distance < 10)) return null;
  const angle = (Math.atan2(dx, -dy) * 180 / Math.PI + 360) % 360;
  if (previous !== null) {
    const difference = Math.abs((angle - previous * 22.5 + 540) % 360 - 180);
    if (difference <= 14.25) return previous;
  }
  return Math.round(angle / 22.5) % 16;
}
