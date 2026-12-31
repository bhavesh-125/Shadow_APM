"""Standalone diagnostics for Windows timer behavior. No changes to timer settings."""
import asyncio
import gc
import json
from statistics import median
import sys
from time import perf_counter, process_time

from backend.tests.shield_gate import percentile
from backend.tests.test_stage3_evaluation import working_set_mib


async def sample(ms, rss):
    lag, work = [], []
    gc.collect()
    blocks = sys.getallocatedblocks()
    start, cpu = perf_counter(), process_time()
    for _ in range(80):
        before = perf_counter()
        await asyncio.sleep(ms / 1000)
        wake = perf_counter()
        if rss:
            working_set_mib()
        work.append(1000 * (perf_counter() - wake))
        lag.append(1000 * (wake - before) - ms)
    wall = perf_counter() - start
    return dict(ms=ms, rss=rss, n=len(lag), elapsed=1000 * wall,
                cpu=100 * (process_time() - cpu) / wall,
                lag=[median(lag), percentile(lag), percentile(lag, 99), max(lag)],
                work95=percentile(work), blocks=sys.getallocatedblocks() - blocks)


async def main():
    for trial in range(1, 6):
        for ms, rss in ([(5, False), (5, True), (20, False)] if trial % 2 else
                        [(20, False), (5, True), (5, False)]):
            row = await sample(ms, rss)
            print("TIMER", json.dumps(dict(trial=trial, **row)), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
