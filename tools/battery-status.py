#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Read Linux battery telemetry. Never writes charger settings or estimates SOC."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import time

FIELDS = ('status', 'health', 'present', 'capacity', 'voltage_now', 'current_now',
          'power_now', 'temp', 'charge_now', 'charge_full', 'charge_full_design',
          'cycle_count', 'time_to_empty_avg', 'time_to_full_avg',
          'charge_control_end_threshold')
TEXT_FIELDS = {'status', 'health'}
RANGES = {
    'present': (0, 1), 'capacity': (0, 100), 'voltage_now': (1500000, 5500000),
    'current_now': (-10000000, 10000000), 'power_now': (-55000000, 55000000),
    'temp': (-400, 850), 'charge_now': (0, 20000000),
    'charge_full': (1, 20000000), 'charge_full_design': (1, 20000000),
    'cycle_count': (0, 1000000), 'time_to_empty_avg': (0, 31536000),
    'time_to_full_avg': (0, 31536000), 'charge_control_end_threshold': (1, 100),
}


def select_supply(root, name=None):
    if name is not None:
        if not re.fullmatch(r'[A-Za-z0-9_.:-]+', name) or name in ('.', '..'):
            raise ValueError('Invalid power-supply name')
        candidates = [root / name]
    elif (root / 'picasso-battery').exists():
        candidates = [root / 'picasso-battery']
    else:
        candidates = []
        for path in sorted(root.glob('*')):
            try:
                if (path / 'type').read_text().strip() == 'Battery':
                    candidates.append(path)
            except OSError:
                continue
    if len(candidates) > 1:
        raise ValueError('Multiple batteries; select one explicitly with --supply')
    if not candidates:
        return None
    path = candidates[0]
    try:
        if (path / 'type').read_text().strip() != 'Battery':
            raise ValueError('Selected supply is not a battery')
    except FileNotFoundError:
        return None
    return path


def collect(root=Path('/sys/class/power_supply'), name=None):
    path = select_supply(Path(root), name)
    result = {
        'observed_at_utc': datetime.now(timezone.utc).isoformat(),
        'available': path is not None, 'supply': path.name if path else None,
        'read_only': True, 'soc_estimated_from_voltage': False,
        'unsupported_or_failed_fields': [],
    }
    raw = {}
    for field in FIELDS:
        value = None
        if path is not None:
            try:
                text = (path / field).read_text().strip()
                if field in TEXT_FIELDS:
                    value = text
                else:
                    value = int(text)
                    low, high = RANGES[field]
                    if not low <= value <= high:
                        raise ValueError('Out-of-range telemetry')
            except (OSError, ValueError):
                result['unsupported_or_failed_fields'].append(field)
                value = None
        raw[field] = value
    result.update(raw=raw, status=raw['status'] or 'Unknown',
                  remaining_percent=raw['capacity'],
                  reported_charge_limit_percent=raw['charge_control_end_threshold'])
    limit = raw['charge_control_end_threshold']
    result['maximum75_reported_by_backend'] = (limit <= 75) if limit is not None else None
    result['physical_charge_limit_verified_by_this_tool'] = False
    result['voltage_v'] = raw['voltage_now'] / 1000000 if raw['voltage_now'] is not None else None
    result['current_ma'] = raw['current_now'] / 1000 if raw['current_now'] is not None else None
    result['temperature_c'] = raw['temp'] / 10 if raw['temp'] is not None else None
    power = raw['power_now']
    if power is None and raw['voltage_now'] is not None and raw['current_now'] is not None:
        power = raw['voltage_now'] * raw['current_now'] / 1000000
        result['net_power_source'] = 'voltage_times_current_non_atomic_estimate'
    elif power is not None:
        result['net_power_source'] = 'battery_power_supply'
    else:
        result['net_power_source'] = None
    result['battery_net_power_w'] = power / 1000000 if power is not None else None
    # Linux ABI: positive battery current = charging. Do not silently flip it.
    current = raw['current_now']
    inconsistent = (current is not None and
                    ((result['status'] == 'Charging' and current < 0) or
                     (result['status'] == 'Discharging' and current > 0)))
    if power is not None and current is not None and power * current < 0:
        inconsistent = True
    result['current_status_inconsistent'] = inconsistent
    charging = result['status'] == 'Charging' and not inconsistent and current is not None and current > 0
    result['charging_speed_ma'] = current / 1000 if charging else None
    result['charging_speed_w'] = max(0, power / 1000000) if charging and power is not None else None
    result['constant_current_estimate_to_limit_seconds'] = None
    capacity = raw['capacity']
    result['charging_at_or_above_reported_limit'] = bool(charging and limit is not None and
                                                        capacity is not None and capacity >= limit)
    full = raw['charge_full']
    if charging and limit is not None and capacity is not None and full is not None:
        seconds = max(0, limit - capacity) * full * 36 / current
        result['constant_current_estimate_to_limit_seconds'] = math.ceil(seconds)
    result['estimate_assumptions'] = 'Fixed present net current and learned full charge; not a charging guarantee or CV/thermal prediction'
    result['power_interpretation'] = 'Net battery power, not USB input power, adapter rating or wall power'
    return result


def human(result):
    def value(name, unit=''):
        v = result[name]
        return 'unknown' if v is None else f'{v:g}{unit}'
    if not result['available']:
        return 'Battery unavailable: no Linux battery provider. Remaining charge and75% limit are unknown.'
    return '\n'.join([
        f"Battery: {result['status']} ({result['supply']})",
        'Remaining: ' + value('remaining_percent', '%'),
        'Voltage: ' + value('voltage_v', ' V'),
        'Net current: ' + value('current_ma', ' mA'),
        'Net battery power: ' + value('battery_net_power_w', ' W'),
        'Charging speed: ' + value('charging_speed_ma', ' mA') + ' / ' + value('charging_speed_w', ' W'),
        'Temperature: ' + value('temperature_c', ' C'),
        'Backend-reported charge limit: ' + value('reported_charge_limit_percent', '%'),
        'Constant-current estimate to limit: ' + value('constant_current_estimate_to_limit_seconds', ' s'),
        'Current/status mismatch: ' + str(result['current_status_inconsistent']),
        'Charging at/above reported limit: ' + str(result['charging_at_or_above_reported_limit']),
        'Read-only; no physical charge-limit verification. Net power is not adapter power.',
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--supply', help='Explicit battery power-supply name')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--watch', type=float, metavar='SECONDS', help='Read-only refresh interval, minimum1s')
    args = parser.parse_args()
    if args.watch is not None and (not math.isfinite(args.watch) or args.watch < 1):
        parser.error('--watch must be finite and at least1 second')
    while True:
        try:
            result = collect(name=args.supply)
        except (OSError, ValueError) as exc:
            parser.exit(2, str(exc) + '\n')
        print(json.dumps(result, indent=2) if args.json else human(result), flush=True)
        if args.watch is None:
            return 0 if result['available'] else 2
        time.sleep(args.watch)


if __name__ == '__main__':
    raise SystemExit(main())
