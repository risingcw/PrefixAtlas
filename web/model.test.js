"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {memory,price} = require("./model");

function fixture(file) {
  const [names,...rows] = fs.readFileSync(path.join(__dirname,"..","data",file),"utf8").trim().split(/\r?\n/);
  const keys = names.split(",");
  return rows.map(line => Object.fromEntries(line.split(",").map((v,i) => [keys[i],Number(v)])));
}

test("both models match the Python and native block audit", () => {
  for (const row of fixture("classroom.csv")) {
    for (const model of [8,14]) {
      const m = memory({model,docs:row.documents,shared:6,blocks:8192});
      assert.equal(m.gib, row["kv_"+model+"b_gib"]);
      assert.equal(m.saved*100,row.saved_pct);
    }
  }
});

test("closed form matches the Go LRU trace", () => {
  for (const row of fixture("cachetrace.csv")) {
    const m = memory({model:14,docs:row.documents,shared:6,blocks:row.capacity_blocks});
    assert.equal(m.hits*100,row.hit_pct);
  }
});

test("a single block can change the LRU threshold", () => {
  const x = {model:14,docs:4,shared:6};
  assert.equal(memory({...x,blocks:2047}).hits,0);
  assert.equal(memory({...x,blocks:2048}).hits,0.5625);
  assert.equal(memory({...x,blocks:2048,shared:0}).gib,20);
  assert.throws(() => memory({...x,blocks:-1}));
});

test("eligibility takes precedence over parity", () => {
  const c = {a:.4,b:.7,x:100,y:175,t:1000,u:800,slo:1000};
  assert.equal(price(c).winner,"Equal cost");
  assert.equal(price({...c,y:150}).winner,"RTX 4090");
  assert.equal(price({...c,y:150,slo:900}).winner,"RTX 5090");
  assert.equal(price({...c,slo:700}).winner,"Neither card");
  assert.throws(() => price({...c,a:NaN}));
  assert.throws(() => price({...c,y:0}));
});
