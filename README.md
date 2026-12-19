# Zero@City Meter Validator

Offline Python tool for checking a single electricity meter against its daily total. It flags missing intervals, duplicate timestamps and mismatches. Zero consumption and missing data are distinct. No API, account or live data is included.

## Quick start

Use Python 3.9+ with the IANA time-zone database available. From the repository folder:

```sh
python3 meter_validator.py --self-test
```

## Runnable synthetic example

The spring clock change in Helsinki makes this a 23-hour day. The input below is entirely synthetic: 92 readings of 0.25 kWh each.

```sh
python3 - <<'PY' | python3 meter_validator.py
from datetime import datetime, timedelta
import json

start = datetime.fromisoformat("2027-03-27T22:00:00+00:00")
rows = [{"timestamp": (start + timedelta(minutes=15*i)).isoformat(),
         "kwh": "0.25"} for i in range(92)]
json.dump({"day": "2027-03-28", "tz": "Europe/Helsinki",
           "interval": 15, "daily_kwh": "23.00", "readings": rows}, __import__("sys").stdout)
PY
```

Expected: `match`, 92 accepted readings and `23.00` kWh. To see a failure with the same row count, add `rows[-1] = rows[0]` before `json.dump`: the result should be `invalid_readings`, report one missing and one duplicate timestamp, and withhold the interval total.

## Input and output

- Submit one meter and one local calendar day per JSON object. Readings must be interval energy in kWh, not cumulative register values or instantaneous kW. Provide interval-start timestamps in UTC or with the correct local UTC offset. Choose 15- or 60-minute intervals.
- Omit `daily_kwh` if the reference total is unavailable. The tool does not substitute zero or infer missing values. The default comparison tolerance is 0.001 kWh.
- Exit codes: `0` match; `1` validation result other than match; `2` invalid input. This tool does not certify meters, verify the source of an export or establish energy savings.

## Pilot feedback

If you try this in an existing meter-data workflow, open an issue with your Python version, what you expected, what happened and whether you used it again. Include only synthetic or safely redacted evidence. Do not post credentials, meter IDs or raw production exports. An optional link to an integration or a reproducible test helps others verify the use case. No external deployment is claimed.

[MIT license](LICENSE).
