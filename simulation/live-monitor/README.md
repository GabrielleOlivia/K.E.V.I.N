# Monitor prototype · v3

Use this browser UI to inspect the training display, recorded sensor motion and virtual scenarios. For the two current firmware targets, start with the [SensorHub guide](../../hardware/sensorhub/samd21-pressure-a2-tof-b2/HANDOFF.md). This prototype's automatic serial startup was written for older experimental firmware.

## Run offline

From the repository root with Python 3.10 or newer, run the following in PowerShell. On Linux, substitute `python3` for `py -3`.

```powershell
cd simulation/live-monitor
py -3 server.py --port 8766 --no-open
```

Open [the local monitor](http://127.0.0.1:8766/). Under **Data source**, select **Recorded** to replay [the saved fixture](assets/recorded_bench.json) or **Virtual** for synthetic input. The initial LIVE COM3 selection waits for a connection. Leave **Connect + start** untouched during offline use. Stop the server with Ctrl+C.

The physiological responses, sounds and thresholds are teaching models. A distance change indicates target motion. Raw pressure does not establish airflow or delivered volume. No physical chest board is needed for either offline mode.

## Tests

Run in this directory with Python and Node.js.

```powershell
py -3 -m unittest discover -s tests -v
node tests/test_cpr_rate_display.js
node tests/test_monitor_audio.js
```

The [original monitor notes](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/be08b0920761dac35545672d3fbcc6b4694b0eca/simulation/live-monitor/README.md) document older wiring and live-mode experiments. The [scenario lab](../../integration/README.md) is a separate application and uses port 8765 by default.
