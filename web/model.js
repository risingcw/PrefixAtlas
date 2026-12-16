"use strict";
// All 16 readers access their document first, then their unique suffix.
// In this round-robin trace each prefix block recurs after docs*512-1
// different blocks, so an LRU hit needs at least docs*512 slots.
function memory({model, docs, shared, blocks}) {
  if (![8, 14].includes(model) || ![1, 2, 4, 8, 16].includes(docs) ||
      !Number.isInteger(shared) || shared < 0 || shared > 7 ||
      !Number.isInteger(blocks) || blocks < 0 || blocks > 8192) {
    throw new RangeError("Invalid classroom input");
  }
  const unique = 16 * (8 - shared), copies = docs * shared;
  const saved = 1 - (unique + copies) / 128;
  const minimum = docs * 512;
  return {unique, copies, saved, minimum, hits: blocks >= minimum ? saved : 0,
          gib: (model === 14 ? 20 : 18) * (1 - saved)};
}

function price({a, b, x, y, t, u, slo}) {
  if (![a,b,x,y,t,u,slo].every(Number.isFinite) || Math.min(a,b,x,y,slo) <= 0 ||
      Math.min(t,u) < 0) throw new RangeError("Invalid rental inputs");
  const costs = [a / x, b / y].map(v => v * 1e6 / 3600);
  const parity = a * y / x;
  if (![...costs, parity].every(v => Number.isFinite(v) && v > 0)) {
    throw new RangeError("Values out of range");
  }
  const tie = Math.abs(b - parity) <= 1e-9 * Math.max(b, parity);
  let winner;
  if (t > slo && u > slo) winner = "Neither card";
  else if (t > slo) winner = "RTX 5090";
  else if (u > slo) winner = "RTX 4090";
  else winner = tie ? "Equal cost" : b < parity ? "RTX 5090" : "RTX 4090";
  return {costs, parity, winner};
}

if (typeof module !== "undefined") module.exports = {memory, price};
