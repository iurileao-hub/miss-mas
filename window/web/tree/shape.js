// The shape of the tree, and numbers that come out the same on every phone and every day.
import { Vector3 } from "../vendor/three-0.188.0.js";

export const FOOT = 0.62;
export const TIP = 4.5;

export const clamp = (value, low = 0, high = 1) => Math.min(high, Math.max(low, value));
export const mix = (a, b, t) => a + (b - a) * t;
export const vec = (x = 0, y = 0, z = 0) => new Vector3(x, y, z);

/** How far the branches reach at a given height. */
export const reach = (y) => 1.66 * clamp(1 - (y - FOOT) / (TIP - FOOT), 0.015) ** 0.9;

/** A point around the trunk. Angle zero faces the visitor. */
export const around = (angle, radius, y) => vec(Math.sin(angle) * radius, y, Math.cos(angle) * radius);

export function dice(seed) {
  let state = seed;
  const roll = () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return { roll, between: (low, high) => low + (high - low) * roll() };
}

/**
 * Where ornaments hang. The first ones face the visitor and the rest go around. Each new place is the
 * one farthest from all the others, and the order never changes: an ornament keeps its place for life.
 */
export const PLACES = (() => {
  const free = [];
  for (let y = 1.12; y <= 3.75; y += 0.14) {
    for (let angle = -Math.PI; angle < Math.PI; angle += 0.16) {
      free.push({ angle, y, at: around(angle, reach(y) + 0.17, y) });
    }
  }
  const taken = [free.reduce((best, place) => (Math.hypot(place.angle + 0.12, place.y - 1.75) < Math.hypot(best.angle + 0.12, best.y - 1.75) ? place : best))];
  while (taken.length < 40) {
    const front = taken.length < 8 ? 1.05 : 9;
    let best = null;
    let widest = -1;
    for (const place of free) {
      if (Math.abs(place.angle) > front) continue;
      const room = Math.min(...taken.map((other) => other.at.distanceTo(place.at)));
      if (room > widest) [best, widest] = [place, room];
    }
    taken.push(best);
  }
  return taken;
})();
