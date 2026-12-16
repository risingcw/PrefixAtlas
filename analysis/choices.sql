-- One row per tested GPU pair, with both cache arms side by side.
CREATE TABLE choices (
    model TEXT NOT NULL,
    documents INTEGER NOT NULL CHECK(documents IN (1,2,4,8,16)),
    host INTEGER NOT NULL CHECK(host BETWEEN 1 AND 4),
    seed INTEGER NOT NULL CHECK(seed BETWEEN 1 AND 3),
    workload TEXT NOT NULL,
    arm TEXT NOT NULL CHECK(arm IN ('base', 'cache')),
    choice TEXT NOT NULL CHECK(choice IN ('4090','5090','tie','neither')),
    threshold REAL NOT NULL CHECK(threshold > 0),
    PRIMARY KEY(model,documents,host,seed,workload,arm)
) WITHOUT ROWID;

CREATE VIEW pairs AS
SELECT model, documents, host, seed, workload,
       MAX(CASE WHEN arm = 'base' THEN choice END) AS baseline,
       MAX(CASE WHEN arm = 'cache' THEN choice END) AS cached,
       MAX(CASE WHEN arm = 'base' THEN threshold END) AS baseline_usd_h,
       MAX(CASE WHEN arm = 'cache' THEN threshold END) AS cached_usd_h
  FROM choices
 GROUP BY model, documents, host, seed, workload;

-- Mark changes between eligible GPU choices separately from ties and failures.
CREATE VIEW transitions AS
SELECT model, documents, workload, host,
       COUNT(*) AS repeats,
       SUM(CASE WHEN baseline = '4090' AND cached = '5090' THEN 1 ELSE 0 END) AS to_5090,
       SUM(CASE WHEN baseline = '5090' AND cached = '4090' THEN 1 ELSE 0 END) AS to_4090,
       SUM(CASE WHEN cached = 'neither' THEN 1 ELSE 0 END) AS cache_ineligible,
       SUM(CASE WHEN cached = 'tie' THEN 1 ELSE 0 END) AS cache_ties,
       ROUND(MIN(cached_usd_h), 6) AS low_usd_h,
       ROUND(MAX(cached_usd_h), 6) AS high_usd_h
  FROM pairs
 GROUP BY model, documents, workload, host;
