"""Private Zero@City pilot extraction: validate one meter's interval-start kWh.
No network, provider data, credentials or external dependencies.
CLI reads JSON from stdin. Run --self-test for synthetic checks.
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo
import json
import sys


def energy(value):
    if type(value) not in (str, int, float, Decimal):
        raise ValueError("invalid kWh")
    try:
        n = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("invalid kWh") from exc
    if not n.is_finite() or not 0 <= n <= 10**12:
        raise ValueError("invalid kWh")
    return n


def validate(day, tz, readings, daily_kwh=None, interval=15, tolerance="0.001"):
    if type(interval) is not int or interval not in (15, 60):
        raise ValueError("interval must be 15 or 60 minutes")
    local_day, zone = date.fromisoformat(day), ZoneInfo(tz)
    start = datetime.combine(local_day, time(), zone).astimezone(timezone.utc)
    end = datetime.combine(local_day + timedelta(days=1), time(), zone).astimezone(timezone.utc)
    step = timedelta(minutes=interval)
    count, remainder = divmod(end - start, step)
    if remainder or not count:
        raise ValueError("local day is not aligned to this interval")
    expected = {start + j * step for j in range(count)}
    seen, duplicate, bad = {}, set(), []
    for index, row in enumerate(readings, 1):
        try:
            stamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
            if stamp.utcoffset() is None or stamp.astimezone(zone).utcoffset() != stamp.utcoffset() and stamp.utcoffset() != timedelta(0):
                raise ValueError("use UTC or the correct local offset")
            stamp = stamp.astimezone(timezone.utc)
            if stamp not in expected:
                raise ValueError("outside window or off interval grid")
            value = energy(row["kwh"])
        except (AttributeError, TypeError, KeyError, ValueError, OverflowError) as exc:
            bad.append({"row": index, "reason": str(exc)})
            continue
        if stamp in seen:
            duplicate.add(stamp)
        else:
            seen[stamp] = value
    missing = expected.difference(seen)
    daily = None if daily_kwh is None else energy(daily_kwh)
    threshold = energy(tolerance)
    complete = not (bad or missing or duplicate)
    summed = sum(seen.values(), Decimal(0)) if complete else None
    delta = summed - daily if summed is not None and daily is not None else None
    status = ("invalid_readings" if not complete else "daily_total_missing" if delta is None
              else "mismatch" if abs(delta) > threshold else "match")
    def stamps(items):
        return [x.isoformat() for x in sorted(items)]
    return {"status": status, "expected": count, "accepted_unique": len(seen),
            "missing": stamps(missing), "duplicate": stamps(duplicate), "rejected": bad,
            "interval_kwh": None if summed is None else str(summed),
            "daily_kwh": None if daily is None else str(daily),
            "difference_kwh": None if delta is None else str(delta)}


def self_test():
    def fixture(day, hour, count):
        first = datetime.fromisoformat(day + "T" + hour + ":00:00+00:00")
        return [{"timestamp": (first + k * timedelta(minutes=15)).isoformat(), "kwh": 0}
                for k in range(count)]
    day, tz = "2026-01-02", "Europe/Helsinki"
    rows = fixture("2026-01-01", "22", 96)
    def check(rows, daily=0):
        return validate(day, tz, rows, daily)
    assert check(rows)["interval_kwh"] == "0" and check(rows)["status"] == "match"
    assert check(rows, None)["status"] == "daily_total_missing"
    assert check(rows[:-1])["interval_kwh"] is None and len(check(rows[:-1])["missing"]) == 1
    assert len(check(rows + [rows[0]])["duplicate"]) == 1
    assert check(rows, "0.001")["status"] == "match"
    assert check(rows, "0.002")["status"] == "mismatch"
    assert len(check(rows + [{"timestamp": "2026-01-02T03:00:00", "kwh": 0}])["rejected"]) == 1
    assert len(check(rows + [dict(rows[0], kwh="NaN")])["rejected"]) == 1
    assert validate("2026-03-29", tz, fixture("2026-03-28", "22", 92), 0)["status"] == "match"
    assert validate("2026-10-25", tz, fixture("2026-10-24", "21", 100), 0)["status"] == "match"
    print("10 synthetic self-tests passed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        try:
            result = validate(**json.load(sys.stdin, parse_float=Decimal))
            print(json.dumps(result, indent=2))
            sys.exit(0 if result["status"] == "match" else 1)
        except (TypeError, ValueError, KeyError, OverflowError) as exc:
            print(str(exc), file=sys.stderr)
            sys.exit(2)
