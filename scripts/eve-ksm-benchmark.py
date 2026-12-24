#!/usr/bin/env python3
"""Read-only host benchmark for EVE PSS, KSM and CPU, with CSV output."""
import argparse
import csv
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import time

PROC = Path("/proc")
KSM = Path("/sys/kernel/mm/ksm")
MIB = 1024 * 1024
HZ = os.sysconf("SC_CLK_TCK")


def pgrep(name):
    result = subprocess.run(["pgrep", "-x", name], capture_output=True, text=True)
    return [int(p) for p in result.stdout.split()]


def read_fields(path):
    fields = {}
    try:
        for line in path.read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2:
                fields[parts[0].rstrip(":")] = parts[1]
    except OSError:
        pass
    return fields


def ticks(pid):
    stat = (PROC / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return int(stat[11]) + int(stat[12]), int(stat[19])


def counter(name):
    try:
        return int((KSM / name).read_text())
    except (OSError, ValueError):
        return None


def total(fields, key, divisor=1):
    if any(key not in f for f in fields):
        return None
    return round(sum(int(f[key]) for f in fields) / divisor, 2)


def sample(pids, daemon):
    now = time.monotonic()
    times = {pid: ticks(pid) for pid in pids}
    try:
        daemon_ticks = ticks(daemon) if daemon else None
    except OSError:
        daemon_ticks = None
    mem = [read_fields(PROC / str(pid) / "smaps_rollup") for pid in pids]
    stat = [read_fields(PROC / str(pid) / "ksm_stat") for pid in pids]
    system = read_fields(PROC / "meminfo")
    flags = [f.get("ksm_merge_any", "unknown") for f in stat]
    return now, times, daemon_ticks, {
        "pss_mib": total(mem, "Pss", 1024),
        "swap_pss_mib": total(mem, "SwapPss", 1024),
        "system_available_mib": total([system], "MemAvailable", 1024),
        "ksm_merge_any_yes": flags.count("yes") if "unknown" not in flags else None,
        "client_ksm_merging_pages": total(stat, "ksm_merging_pages"),
        "client_ksm_zero_pages": total(stat, "ksm_zero_pages"),
        "client_ksm_estimated_profit_mib": total(stat, "ksm_process_profit", MIB),
        "system_ksm_run": counter("run"),
        "system_ksm_full_scans": counter("full_scans"),
        "system_ksm_pages_sharing": counter("pages_sharing"),
        "system_ksm_zero_pages": counter("ksm_zero_pages"),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=float, default=10)
    parser.add_argument("--duration", type=float, default=600, help="seconds; 0 = until interrupted")
    parser.add_argument("--clients", type=int, default=3)
    args = parser.parse_args()
    if args.interval <= 0 or args.duration < 0 or args.clients <= 0:
        parser.error("interval and clients must be positive; duration must be nonnegative")
    pids = pgrep("exefile.exe")
    if len(pids) != args.clients:
        parser.error(f"expected {args.clients} EVE clients, found {len(pids)}: {pids}")
    daemons = pgrep("ksmd")
    daemon = daemons[0] if daemons else None
    print(f"Tracking EVE PIDs {pids}; ksmd PID {daemon}", file=sys.stderr)
    prev = sample(pids, daemon)
    start = prev[0]
    writer = csv.DictWriter(sys.stdout, fieldnames=[
        "timestamp", "elapsed_s", "eve_cpu_pct", "ksmd_cpu_pct", *prev[3]])
    writer.writeheader()
    try:
        while not args.duration or time.monotonic() - start < args.duration:
            time.sleep(args.interval)
            if set(pgrep("exefile.exe")) != set(pids):
                raise RuntimeError("EVE client set changed; restart the benchmark")
            cur = sample(pids, daemon)
            if any(cur[1][pid][1] != prev[1][pid][1] for pid in pids):
                raise RuntimeError("EVE PID was reused; restart the benchmark")
            seconds = cur[0] - prev[0]
            eve = sum(cur[1][pid][0] - prev[1][pid][0] for pid in pids)
            kcpu = None
            if cur[2] and prev[2] and cur[2][1] == prev[2][1]:
                kcpu = round((cur[2][0] - prev[2][0]) / HZ / seconds * 100, 2)
            writer.writerow({
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "elapsed_s": round(cur[0] - start, 1),
                "eve_cpu_pct": round(eve / HZ / seconds * 100, 2),
                "ksmd_cpu_pct": kcpu,
                **cur[3],
            })
            sys.stdout.flush()
            prev = cur
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError) as exc:
        parser.exit(1, f"Benchmark stopped: {exc}\n")


if __name__ == "__main__":
    main()
