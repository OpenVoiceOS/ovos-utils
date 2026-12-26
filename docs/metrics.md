# Performance metrics
<!-- agent-hint
covers: how to time code and turn on the opt-in metrics endpoint
source: ovos_utils/metrics.py, ovos_utils/prometheus.py
generated: no
verify: python3 docs/check_examples.py
see: prerelease-quirks.md
-->

`ovos_utils.metrics` and `ovos_utils.prometheus` give latency histograms and a `/metrics` endpoint in the Prometheus text format. Any OVOS process can use them.

Metrics are off by default. `OVOS_METRICS_ENABLED=true` turns on the recording and the endpoint. `OVOS_METRICS_HOST` (default `127.0.0.1`) and `OVOS_METRICS_PORT` (default `9474`) set the address of the endpoint.

## Time code

```python
from ovos_utils.metrics import LatencyHistogram

STAGE = LatencyHistogram("ovos_audio_playback_start_ms")

with STAGE.measure() as measurement:
    measurement.pause()   # do not count the next part
    measurement.resume()

@STAGE.timed
def handler():
    pass
```

`measure()` records the time when the block ends, also after an exception.

`observe_ms(value)` records one duration in milliseconds. It does nothing while recording is off. A negative value counts as zero. A value that is not finite raises `ValueError`.

`snapshot()` returns `name`, `count`, `sum_ms` and the cumulative `buckets`. The `enabled` argument of the constructor takes a function that decides if the histogram records.

`Stopwatch` in the same module measures one duration with `start()` and `stop()`. It does not add to a histogram.

## Serve the metrics

```python
from ovos_utils.metrics import LatencyHistogram
from ovos_utils.prometheus import start_metrics_server, stop_metrics_server

STAGE = LatencyHistogram("ovos_audio_playback_start_ms")

server = start_metrics_server([("audio", lambda: {STAGE.name: STAGE.snapshot()})])
stop_metrics_server(server)
```

`start_metrics_server()` returns `None` when metrics are off or the endpoint cannot start. It logs a bad port or a port in use and does not raise.

A collector is a function that returns `{metric_name: snapshot}`. A snapshot is a histogram snapshot, or `{"type": "counter", "value": n}`. A counter name must end in `_total`. A name that ends in `_ms` is served as `_seconds`.

The endpoint answers `500` when one collector raises or two collectors give the same name.

## Add a collector from a plugin

A plugin registers its collector in the `ovos.performance.metrics` entry point group. The server loads the group when it starts. It logs and skips an entry point that it cannot import, or that is not callable. It does not skip a plugin collector that raises when the server calls it: the endpoint then answers `500`.

---
[← Utilities](utilities.md) · [Home](index.md) · [Next →](prerelease-quirks.md)
