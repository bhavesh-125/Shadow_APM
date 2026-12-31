# Regression evidence and commands

Windows 11 build 26300, 12 logical CPUs, CPython 3.13.1, PostgreSQL 16.13. Python source SHA-256 over sorted relative path, NUL and bytes per file, concatenated by tree. backend/app 12582a1632bcee6b1e85e82f3c30ae2ba3a9ee2f46c09a888ad481987e1f7b49 and backend/tests af7d90c722b3bba94b7b2e40cfc46394614110c8293c995672f8beaebb823217. MovieBookingAPI app, common and deps hashes and both dependency inventories matched the 4.9C snapshot.

| Run | Passed | Seconds | Warnings |
|---|---|---|---|
| Pre-change storage and trace | 2 | 24.39 | 1 |
| Post-change trace, timer, policy, writer | 36 | 28.92 | 1 |
| SHIELD focused | 169 | 38.96 | 1 |
| Full ShadowAPM including Stage 3 | 412 | 124.06 | 2 |
| MovieBookingAPI | 21 | 15.64 | 1 |

Overlapping suites. Four timer cases supplement the previous 408. Existing TestClient deprecation and additional HTTP 422 deprecation in full ShadowAPM. Covered broken settings, live synthetic privacy, independent validation, single send, deadlines, cancellation, disconnect, uncertain POST and separate queue failures. The eight-way slow, denied, cancelled and disconnected registry scenarios each retained eight temporary parsed slots totaling 2,220,160 shallow container bytes and verified release. Observed lifetime bounds in ms were 107.05–129.17, 104.18–127.95, 101.72–128.01 and 104.07–127.71 respectively. Unavailable, disabled, above-limit and maximum scenarios reported zero retained slots. These exclude deep scalar and ordinary request buffer costs.

PowerShell from ShadowAPM root, retained isolated cluster only. Run calibration and matrix with both synthetic demo instances available. Use fresh shells for each group of settings. The fixture-owned regression runs required releasing verified original listeners on 9001/9101, then restoring them before matrix work. Sandbox 9002/9102 remained separate. Verified health, templated spans, parent linkage and timing on both instances after restoration.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
if ($LASTEXITCODE) {throw 'identity'}

@'
import asyncio,ctypes,sys
from time import perf_counter
from statistics import median
assert sys.getwindowsversion().build>=19041
win=ctypes.WinDLL("winmm.dll",winmode=0x800)
async def main():
 for t in range(5):
  for hi in ([False,True] if t%2==0 else [True,False]):
   if hi: assert win.timeBeginPeriod(1)==0
   try:
    v=[]
    async def monitor():
     while True:
      s=perf_counter()
      await asyncio.sleep(.005)
      v.append(1000*(perf_counter()-s)-5)
    task=asyncio.create_task(monitor())
    start=perf_counter()
    for i in range(48): await asyncio.sleep(.020)
    task.cancel()
    await asyncio.gather(task,return_exceptions=True)
    print(t+1,hi,len(v),round(median(v),3),round(sorted(v)[(95*len(v)-1)//100],3),round(1000*(perf_counter()-start),2))
   finally:
    if hi: assert win.timeEndPeriod(1)==0
asyncio.run(main())
'@ | .venv\Scripts\python.exe -B -

$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
# Before changes
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_calibration.py
# After changes
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_calibration.py::test_trace_attribution backend/tests/test_proxy_scheduling.py backend/tests/test_proxy_policy.py backend/tests/test_observation_worker.py
```

```powershell
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/test_shield_isolation.py backend/tests/test_shield_live.py backend/tests/test_shield_integration.py backend/tests/test_shield_json.py backend/tests/test_shield_privacy.py backend/tests/test_shield_worker.py backend/tests/test_shield_projection.py backend/tests/test_shield_policy.py
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no
```

From D:\ShadowAPM_Demo_Apps\MovieBookingAPI using its own environment

```powershell
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no
```

First complete matrix from ShadowAPM

```powershell
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_final.py::test_complete_matrix
```

Isolated identity shadowapm_stage3_test on 64213, server version 160013, verified and stopped after the first run. Read-only primary check returned shadowapm at c728c4191c0a. No local .env, primary schema or independent source changes.

## Archival repeat

After session interruption, restarted the isolated cluster. The [first archival attempt](task-4.9-closure-repeat.txt) completed seeded privacy but failed during direct GET setup in 8.60 s. The four demo listeners were absent. Restored both owned fixtures, verified fresh trace linkage and repeated the identical matrix with direct output capture. The failed command used the same pytest invocation with redirection to task-4.9-closure-repeat.txt. The complete repeat uses the following commands.

```powershell
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
if ($LASTEXITCODE) {throw 'identity'}
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_final.py::test_complete_matrix > docs/evidence/stage-4/task-4.9-closure-matrix.txt
$code=$LASTEXITCODE
Get-Content docs/evidence/stage-4/task-4.9-closure-matrix.txt -Tail 10
exit $code
```

Verified and stopped the isolated instance again after the repeat. The primary read-only revision was unchanged.

```powershell
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
if ($LASTEXITCODE) {throw 'identity'}
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
if ($LASTEXITCODE) {throw 'stop'}
.venv\Scripts\python.exe -B -c "from backend.app.database import SessionLocal
from sqlalchemy import text
with SessionLocal() as session:
    session.execute(text('SET TRANSACTION READ ONLY'))
    print(session.execute(text('SELECT current_database(), version_num FROM alembic_version')).one())"
git diff --check
git diff --cached --stat
git status --short --branch --untracked-files=all
```
