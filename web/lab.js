"use strict";
const el = id => document.getElementById(id);
const values = form => Object.fromEntries([...new FormData(form)].map(([k,v]) => [k, Number(v)]));
const pct = x => Number((x * 100).toFixed(2)) + "%";
const fmt = n => n.toLocaleString("en-US");
const money = v => "$" + v.toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 4});
const cells = Array.from({length: 128}, () => el("grid").appendChild(document.createElement("i")));

function showMemory() {
  const input = values(el("config"));
  const result = memory(input);
  el("fraction").textContent = pct(input.shared / 8);
  el("capacity").textContent = fmt(input.blocks) + " blocks";
  el("gib").textContent = result.gib.toFixed(2) + " GiB";
  el("hits").textContent = pct(result.hits);
  el("saved").textContent = pct(result.saved);
  cells.forEach((cell, i) => {
    cell.className = i < result.unique ? "unique" : i < result.unique + result.copies ? "copy" : "";
  });
  el("grid").setAttribute("aria-label", [result.unique + " squares for individual text",
    result.copies + " for document copies", (128-result.copies-result.unique) + " saved"].join(", "));
  el("explain").textContent = result.saved === 0 ?
    "No full prefix blocks recur in this pass. Increasing capacity alone cannot create reuse." :
    input.blocks < result.minimum ?
    "The cache evicts each prefix before its next reader. Try " + fmt(result.minimum) + " blocks." :
    "Every repeated prefix survives until its next reader. This workload needs at least " +
      fmt(result.minimum) + " blocks for that to happen.";
}

function showPrice() {
  const form = el("prices");
  const data = values(form);
  el("limit").textContent = fmt(data.slo) + " ms";
  let result;
  try {
    if (!form.checkValidity()) throw new RangeError();
    result = price(data);
    el("winner").textContent = result.winner;
    el("parity").textContent = "At " + fmt(data.y) + " tokens/s, the 5090 matches the 4090’s cost at " +
      money(result.parity) + " per hour. The latency limit applies separately.";
  } catch {
    el("winner").textContent = "Check inputs";
    el("parity").textContent = "Enter positive rates and speeds, and nonnegative latency values.";
  }
  ["A","B"].forEach((key,i) => {
    el("cost" + key).textContent = result ? money(result.costs[i]) : "—";
    el("bar" + key).style.width = result ? result.costs[i] / Math.max(...result.costs) * 100 + "%" : "0";
  });
}

for (const [name, update] of [["config",showMemory],["prices",showPrice]]) {
  el(name).addEventListener("input", update);
  el(name).addEventListener("reset", () => requestAnimationFrame(update));
  el(name).addEventListener("submit", event => event.preventDefault());
  update();
}
for (const name of ["memory","price"]) {
  el(name + "Tab").addEventListener("click", () => {
    for (const view of ["memory","price"]) {
      el(view).hidden = view !== name;
      el(view + "Tab").setAttribute("aria-pressed",String(view === name));
    }
  });
}
