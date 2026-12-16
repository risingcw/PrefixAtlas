# Offline lab

Download the [source archive](https://github.com/risingcw/PrefixAtlas/archive/refs/heads/main.zip), extract it and open [index.html](index.html) in a modern browser. Keep the directory structure intact so the stylesheet, scripts and logo load. There is no bundler, server, cloud login or telemetry.

**Try the capacity boundary.** Start with 4 documents, a 75% document share and 2,048 blocks. Switch to 8 documents. The ideal memory calculation still shows potential savings, but the serial cache loses every reused block. Increase capacity to 4,096 and the simulated hit rate rises to 37.5%.

**Compare hourly rates.** Switch to GPU pricing. Change the latency limit from 1,000 to 600 ms and then to 300 ms. Only the 5090 qualifies at 600 ms under the supplied example. Both fail at 300 ms. Replace the illustrative inputs with matched throughput and latency measurements for your own workload.

The [JavaScript model](model.js) uses the round-robin formula in [Cachetrace](../tools/cachetrace/README.md). Run `node --test web/model.test.js` from the root with Node.js 20 or later to check it against the published CPU fixtures.
