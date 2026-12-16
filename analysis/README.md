# Comparing repeated runs

The Python loader reads the CSVs printed by `prefixatlas.py cross`. It uses an in-memory SQLite database and the views in [choices.sql](choices.sql). No database or credentials persist.

```bash
python3 analysis/summarize.py examples/synthetic-cross.csv
```

The [fixture](../examples/synthetic-cross.csv) is entirely synthetic. It includes one switch from a 4090 to a 5090 and one tie. It must stay separate from hardware results.

After collecting two matched batches, start a summary from the repository root.

```bash
python3 prefixatlas.py cross runs/4090-h1-8b runs/5090-h1-8b > runs/pair-h1.csv
python3 analysis/summarize.py runs/pair-h1.csv
```

Pass other pair CSVs as additional arguments. Use a single model revision and engine setup per invocation. The exported rows omit the model revision, so check those fields in the original metadata before grouping. Duplicate keys, unmatched arms and nonpositive or non-finite thresholds fail validation.

Each output row keeps one model, workload, document count and host slot together. The switch columns count direct card changes. Ties and cases where neither card qualifies have separate cached-arm counts. Low and high values give the observed range of cached break-even prices. The summary is descriptive. Consult the [study protocol](../METHODS.md) for host-level reporting.
