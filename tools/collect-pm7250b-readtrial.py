#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""PID1-bounded, owned, single PM7250B diagnostic capture; no boot/charger/NV/PON actions.

Private per-boot permit is issued only after the separately authorized temporary
boot. Consumed records survive unload/reload. No auto-enable or read/load retry.
"""
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time

BASE = Path('/opt/picasso-pm7250b-readtrial')
STATE = Path('/var/lib/picasso-pm7250b-readtrial')
UNIT = 'picasso-pm7250b-readtrial.service'
WATCHDOG = 'picasso-pm7250b-readtrial-watchdog.service'
TIMER = 'picasso-pm7250b-readtrial-watchdog.timer'
MODULE = 'picasso_pm7250b_observe'
RELEASE = '7.3.1-picasso-wifi2'
SCOPE = 'pm7250b-identity-and-fixed-diagnostic-read-once'
NODE = Path('/sys/firmware/devicetree/base/soc@0/spmi@c440000/pmic@2/observer@4800')
START_MC, ABORT_MC = 40000, 40000


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def boottime():
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def root_file(path, mode=0o400):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and stat.S_IMODE(info.st_mode) == mode,
            'Wrong protected regular file: ' + path.name)


def pid_start(pid):
    return int(Path('/proc', str(pid), 'stat').read_text().rsplit(')', 1)[1].split()[19])


def child_identity(process):
    try:
        start = pid_start(process.pid)
    except FileNotFoundError:
        require(process.poll() is not None, 'Child identity vanished while apparently live')
        start = None
    return {'pid': process.pid, 'pid_start_ticks': start, 'exited_before_record': start is None}


def record(name, data):
    require('/' not in name and name not in ('.', '..'), 'Record basename required')
    raw = (json.dumps(data, indent=2) + '\n').encode()
    fd = os.open(STATE / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            require(count > 0, 'Short durable record')
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    fd = os.open(STATE, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def validate_policy(p):
    require(p.get('scope') == SCOPE and p.get('authorized') is True and p.get('kernel_release') == RELEASE,
            'Explicit new PM7250B-only permission required')
    require(re.fullmatch(r'[0-9a-f]{32}', p.get('run_token', '')) is not None, 'Invalid run token')
    require(re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', p.get('boot_id', '')) is not None,
            'Invalid boot identity')
    for key in ('collector_sha256', 'module_sha256', 'unit_sha256', 'watchdog_unit_sha256',
                'watchdog_timer_sha256', 'config_sha256', 'fdt_sha256', 'runtime_manifest_sha256', 'activation_sha256'):
        require(re.fullmatch(r'[0-9a-f]{64}', p.get(key, '')) is not None, 'Invalid protected asset pin: ' + key)
    lo, hi = p.get('not_before_boottime'), p.get('not_after_boottime')
    require(all(type(v) in (int, float) and math.isfinite(v) for v in (lo, hi)) and
            0 <= lo < hi <= lo + 300, 'Finite permission window at most300s required')


def read_policy():
    require(os.geteuid() == 0, 'Native root required')
    info = BASE.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and stat.S_IMODE(info.st_mode) == 0o700,
            'Existing protected collector directory required')
    root_file(BASE / 'permit.json')
    p = json.loads((BASE / 'permit.json').read_text())
    validate_policy(p)
    info = STATE.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and stat.S_IMODE(info.st_mode) == 0o700,
            'Existing protected state directory required')
    return p


def invocation(unit):
    inv = os.environ.get('INVOCATION_ID', '')
    require(re.fullmatch(r'[0-9a-f]{32}', inv) is not None and '/' + unit in Path('/proc/self/cgroup').read_text(),
            'Expected PID1 unit/invocation required')
    return inv


def lease_ok(c, p, now, pid, start, inv):
    return (c.get('boot_id') == p['boot_id'] and c.get('run_token') == p['run_token'] and
            c.get('pid') == pid and c.get('pid_start_ticks') == start and c.get('invocation_id') == inv and
            c['created_boottime'] <= now < c['deadline_boottime'] <= p['not_after_boottime'])


def owner_ok(c, p, boot):
    return (c.get('boot_id') == boot == p['boot_id'] and c.get('run_token') == p['run_token'] and
            c.get('module_sha256') == p['module_sha256'] and c.get('initial_module_absent') is True and
            re.fullmatch(r'[0-9a-f]{32}', c.get('invocation_id', '')) is not None and
            type(c.get('pid')) is int and c['pid'] > 1 and type(c.get('pid_start_ticks')) is int)


def temperatures():
    values = {}
    for node in Path('/sys/class/thermal').glob('thermal_zone*'):
        value = int((node / 'temp').read_text())
        require(-10000 <= value <= 150000, 'Invalid thermal telemetry')
        require(any(p.read_text().strip() == '40000' for p in node.glob('trip_point_*_temp')) and
                any(p.read_text().strip() == '110000' for p in node.glob('trip_point_*_temp')),
                'Actual passive40/critical110 protection changed')
        values[node.name] = value
    require(values, 'Missing temperature providers')
    return values


def present():
    return Path('/sys/module', MODULE).exists()


def snapshot_path():
    matches = []
    for device in Path('/sys/bus/platform/devices').glob('*'):
        if (device / 'of_node').exists() and (device / 'of_node').resolve() == NODE.resolve():
            matches.append(device)
    require(len(matches) == 1 and (matches[0] / 'driver').resolve().name == 'picasso-pm7250b-observe',
            'Exactly one bound diagnostic node required')
    return matches[0] / 'snapshot'


def verify_assets(p):
    for path, key in ((BASE / 'collect-pm7250b-readtrial.py', 'collector_sha256'),
                      (BASE / 'picasso-pm7250b-observe.ko', 'module_sha256'),
                      (Path('/etc/systemd/system') / UNIT, 'unit_sha256'),
                      (Path('/etc/systemd/system') / WATCHDOG, 'watchdog_unit_sha256'),
                      (Path('/etc/systemd/system') / TIMER, 'watchdog_timer_sha256')):
        root_file(path)
        require(digest(path) == p[key], 'Pinned asset changed: ' + path.name)


def validate_snapshot(s, now_ns, claim):
    require(s.get('evidence') == 'pm7250b_readonly_diagnostic_v1' and s.get('register_writes') is False and
            s.get('measurement_age_unknown') is True and s.get('not_atomic_or_pack_calibrated') is True and
            s.get('reliable_charging_speed') is False and s.get('implements_charge_limit') is False and
            s.get('capacity_percent') is None and s.get('battery_temperature') is None and
            s.get('charge_limit75_active') is None and s.get('watchdog_operation_verified') is False,
            'Diagnostic uncertainty/control boundary changed')
    start, end = s.get('capture_start_boottime_ns'), s.get('capture_end_boottime_ns')
    require(type(start) is int and type(end) is int and
            claim['created_boottime'] * 1e9 <= start <= end <= now_ns and end - start < 3e9 and
            now_ns - end < 3e9, 'Cached capture predates ownership or acquisition receipt is stale')
    # Acquisition recency is NOT freshness of firmware's lastADC conversion.
    require(s.get('qg_type') == 13 and s.get('qg_subtype') in (3, 4) and s.get('qg_status1', 0) & 0x81 == 0x81,
            'Wrong/not-ready QG peripheral')


def cleanup(p, watchdog=False):
    inv = invocation(WATCHDOG if watchdog else UNIT)
    verify_assets(p)
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    require(boot == p['boot_id'], 'Different boot; no unrelated unload')
    result = {'module_present_before': present(), 'unload_requested': False, 'cleanup_invocation': inv}
    if present():
        require(not (STATE / 'unloaded.json').exists(), 'Ownership ended; refuse unrelated reload')
        root_file(STATE / 'load-intent.json', 0o600)
        claim = json.loads((STATE / 'load-intent.json').read_text())
        require(owner_ok(claim, p, boot), 'Module ownership mismatch')
        if not watchdog:
            require(claim['invocation_id'] == inv, 'Wrong collector invocation')
        else:
            # PID1 timer acts only after the collector group is fully stopped.
            # Do not unload during a live/hung reader or kill/force a module.
            state = subprocess.check_output(['systemctl', 'show', UNIT, '-p', 'ActiveState', '-p', 'MainPID'],
                                            text=True, timeout=3)
            state = dict(line.split('=', 1) for line in state.splitlines())
            require(state['MainPID'] == '0' and state['ActiveState'] in ('inactive', 'failed'),
                    'Collector still live; preserve module and require independent review')
        proc = subprocess.run(['/usr/bin/rmmod', MODULE], capture_output=True, text=True, timeout=5)
        result.update(unload_requested=True, returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)
        record('unload-attempt-' + str(time.monotonic_ns()) + '.json', result)
        require(proc.returncode == 0 and not present(), 'Owned normal unload failed; no force')
        record('unloaded.json', {'boot_id': boot, 'run_token': p['run_token'], 'owner_invocation': claim['invocation_id']})
    require(not present(), 'Diagnostic module remains loaded')
    # Files disappear on driver unbind even though the authorized DT node persists.
    for device in Path('/sys/bus/platform/devices').glob('*'):
        if (device / 'of_node').exists() and (device / 'of_node').resolve() == NODE.resolve():
            require(not (device / 'snapshot').exists() and not (device / 'capture_state').exists(),
                    'Owned diagnostic attributes remain; review')
    result['module_unloaded'] = True
    record('cleanup-' + str(time.monotonic_ns()) + '.json', result)
    return result


def sample(p):
    child = reader = None
    claimed = False
    result = {'status': 'preflight', 'PMIC_writes': False, 'power_actions': False, 'peak_sampled_temperature_mc': 0}
    begin, pid, inv = boottime(), os.getpid(), invocation(UNIT)
    claim = {'boot_id': p['boot_id'], 'run_token': p['run_token'], 'pid': pid, 'pid_start_ticks': pid_start(pid),
             'invocation_id': inv, 'created_boottime': begin, 'deadline_boottime': min(begin + 15, p['not_after_boottime'])}
    def tick():
        require(lease_ok(claim, p, boottime(), os.getpid(), pid_start(pid), invocation(UNIT)), 'PID/start-time lease expired')
        values = temperatures()
        result['peak_sampled_temperature_mc'] = max(result['peak_sampled_temperature_mc'], max(values.values()))
        require(max(values.values()) < ABORT_MC, '40C diagnostic abort; existing65C screen/WLAN gates not weakened')
        return values
    def wait(proc, seconds):
        end = boottime() + seconds
        while proc.poll() is None:
            tick()
            require(boottime() < end, 'Child deadline expired; no retry')
            time.sleep(.05)
        return proc.communicate()
    try:
        require(os.uname().release == RELEASE and Path('/proc/sys/kernel/random/boot_id').read_text().strip() == p['boot_id'],
                'Wrong boot/kernel')
        require(p['not_before_boottime'] <= begin < p['not_after_boottime'], 'Permission window expired')
        verify_assets(p)
        require(digest('/sys/firmware/fdt') == p['fdt_sha256'] and
                hashlib.sha256(gzip.decompress(Path('/proc/config.gz').read_bytes())).hexdigest() == p['config_sha256'],
                'Native FDT/config mismatch')
        base = Path('/opt/picasso-kernel-7.3.1')
        require(digest(base / 'runtime-manifest.json') == p['runtime_manifest_sha256'] and
                digest(base / 'activation.json') == p['activation_sha256'], 'Trial runtime/activation changed')
        activation = json.loads((base / 'activation.json').read_text())
        require(activation['allow_wifi'] is False and activation['allow_wifi_probation'] is False and
                activation['allow_power'] is False, 'Unvalidated RF/power activation present')
        require(not Path('/var/lib/picasso-wifi/dirty.json').exists() and
                not list(Path('/sys/class/net').glob('wlan*')) and
                all(q.read_text().strip() == 'offline' for q in Path('/sys/class/remoteproc').glob('*/state')),
                'RF/NV not closed before diagnostic')
        require(not present() and not (STATE / 'consumed').exists(), 'Observer already present or permission consumed')
        require(NODE.is_dir(), 'Reviewed diagnostic DT node absent')
        require(max(tick().values()) < START_MC, 'Start strictly below40C')
        record('consumed', {**claim, 'scope': SCOPE, 'no_retry': True})
        claimed = True
        record('load-intent.json', {**claim, 'module_sha256': p['module_sha256'], 'initial_module_absent': True})
        subprocess.run(['systemctl', 'start', TIMER], check=True, timeout=3, capture_output=True)
        require(max(tick().values()) < START_MC, 'Thermal start gate changed')
        child = subprocess.Popen(['/usr/bin/insmod', str(BASE / 'picasso-pm7250b-observe.ko'), 'allow_reads=1'],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        record('load-child.json', {**child_identity(child), 'invocation_id': inv})
        out, err = wait(child, 5)
        record('load-return.json', {'returncode': child.returncode, 'stdout': out, 'stderr': err})
        require(child.returncode == 0, 'Module load failed; no retry')
        path = snapshot_path()
        root_file(path)
        tick()
        # Sysfs read runs in an independently PID1-bounded child, parent monitors
        # temperatures/lease. A stuck kernel I/O cannot be safely force-unloaded.
        code = 'import sys;from pathlib import Path;sys.stdout.buffer.write(Path(sys.argv[1]).read_bytes())'
        reader = subprocess.Popen(['/usr/bin/python3', '-I', '-c', code, str(path)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        record('read-attempt.json', {**child_identity(reader), 'invocation_id': inv})
        raw, err = wait(reader, 5)
        record('read-return.json', {'returncode': reader.returncode, 'stderr': err.decode(errors='replace'),
                                    'raw': raw.decode(errors='replace')})
        require(reader.returncode == 0 and len(raw) <= 4096, 'Fixed snapshot read failed or oversized; no retry')
        snapshot = json.loads(raw)
        record('snapshot.json', snapshot)
        validate_snapshot(snapshot, time.clock_gettime_ns(time.CLOCK_BOOTTIME), claim)
        tick()
        result.update(status='sampled_once_nominal_diagnostics_only_not_SOC_or75percent_control', snapshot=snapshot)
    except Exception as exc:
        result.update(status='failed_no_retry', error=type(exc).__name__ + ': ' + str(exc))
    finally:
        blocked = False
        for proc in (reader, child):
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    blocked = True
        if claimed:
            try:
                require(not blocked, 'Child still blocked; no unsafe module unload')
                result['cleanup'] = cleanup(p)
            except Exception as exc:
                result.update(status='cleanup_review_required', cleanup_error=type(exc).__name__ + ': ' + str(exc))
        try:
            values = temperatures()
            result['end_temperatures_mc'] = values
            result['peak_sampled_temperature_mc'] = max(result['peak_sampled_temperature_mc'], max(values.values()))
            require(max(values.values()) < ABORT_MC, '40C final diagnostic abort')
        except Exception as exc:
            result.update(status='thermal_review_required', thermal_error=type(exc).__name__ + ': ' + str(exc))
        result['duration_seconds'] = boottime() - begin
        record('result.json' if claimed else 'refusal-' + str(time.monotonic_ns()) + '.json', result)
    print(json.dumps(result), flush=True)
    return 0 if result['status'].startswith('sampled_once_') else 1


def main():
    require(sys.argv[1:] in (['--sample-once'], ['--cleanup-owned'], ['--watchdog-cleanup']), 'Explicit mode required')
    os.umask(0o077)
    sys.dont_write_bytecode = True
    p = read_policy()
    if sys.argv[1:] == ['--sample-once']:
        return sample(p)
    cleanup(p, sys.argv[1:] == ['--watchdog-cleanup'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
