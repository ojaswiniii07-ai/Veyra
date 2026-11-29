"""Warm loopback API latency, including SQL commits. Generated pixels and test weights only."""
import argparse
import json
import math
import os
from pathlib import Path
import statistics
import sys
import tempfile
from time import perf_counter_ns

from browser_workspace_smoke import ROOT, fresh_database, run, site


def summarize(samples):
    ordered = sorted(samples)
    return {'n': len(ordered), 'p50_ms': round(statistics.median(ordered), 2),
            'p95_ms': round(ordered[math.ceil(.95 * len(ordered))-1], 2)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--samples', type=int, default=50, choices=range(20, 201), metavar='20..200')
    p.add_argument('--pg-bin', type=Path); p.add_argument('--receipt', type=Path)
    args = p.parse_args()
    import httpx
    with tempfile.TemporaryDirectory(prefix='veyra-lat-', dir='/tmp') as temp:
        root = Path(temp)
        with fresh_database(root, args.pg_bin) as url:
            os.environ.update(DATABASE_URL=url, LOCAL_STORAGE_DIR=str(root/'objects'), STORAGE_PROVIDER='local',
                              VEYRA=str(ROOT), APP_ENV='development', VEYRA_AUTH_MODE='local', API_V1_PREFIX='/api/v1',
                              VEYRA_LIVE_EXPLANATIONS='0', VEYRA_FROZEN_BUNDLE=str(root/'absent'), PYTHON_DOTENV_DISABLED='1')
            run([sys.executable, '-m', 'alembic', 'upgrade', 'head'])
            from workspace_fixtures import synthetic_adapter, synthetic_png
            from app.database import engine
            from ml.scripts.config import DEVICE
            blob = synthetic_png(); samples = {'upload_predict_commit': [], 'history_20': [], 'reopen': []}
            try:
                with synthetic_adapter(), site() as address, httpx.Client(base_url=address.split('/ui/')[0], trust_env=False, timeout=20) as client:
                    assert client.get('/api/v1/analyze/status').json()['ready']
                    # Warm preprocessing and DB paths, and fill the history page before sampling.
                    for i in range(20 + args.samples):
                        start = perf_counter_ns()
                        saved = client.post('/api/v1/analyze', content=blob, headers={'Content-Type':'image/png','X-Veyra-Research':'deidentified'})
                        end_save = perf_counter_ns(); assert saved.status_code == 201
                        recent = client.get('/api/v1/analyze/history'); end_history = perf_counter_ns()
                        detail = client.get(saved.headers['location']); end_detail = perf_counter_ns()
                        item = saved.json(); assert detail.json() == item and recent.json()[0]['id'] == item['id']
                        if i >= 20:
                            assert len(recent.json()) == 20
                            for key, ns in zip(samples, (end_save-start, end_history-end_save, end_detail-end_history)):
                                samples[key].append(ns/1_000_000)
            finally:
                engine.dispose()
    result = {'scope':'single sequential warm HTTP client on loopback, generated 96x96 PNG, in-memory 32x32 Torch probe; not release-model latency',
              'database':'PostgreSQL' if args.pg_bin else 'SQLite', 'device':DEVICE, 'warmup':20,
              'latency':{key:summarize(values) for key, values in samples.items()}}
    if args.receipt:
        args.receipt.parent.mkdir(parents=True, exist_ok=True); args.receipt.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
