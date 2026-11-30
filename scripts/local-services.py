#!/usr/bin/env python3
"""Start/stop built services on localhost; logs and process IDs live in .run/."""
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / '.run'
SERVICES = [('config-server', 8888, '/actuator/health'), ('api-gateway', 8080, '/actuator/health')]
SERVICES += [(name + '-service', 8081 + i, '/' + name + '/v3/api-docs') for i, name in enumerate(
    ['identity', 'profile', 'notification', 'post', 'file', 'chat', 'social', 'interaction', 'group'])]

def wait_ready(name, port, path, process):
    for _ in range(180):
        if process.poll() is not None:
            raise RuntimeError(f'{name} exited; inspect .run/{name}.log')
        try:
            with urllib.request.urlopen(f'http://localhost:{port}{path}', timeout=2) as response:
                if response.status == 200:
                    print(f'Ready: {name} :{port}', flush=True)
                    return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError(f'{name} did not become ready; inspect .run/{name}.log')

def start():
    RUN.mkdir(exist_ok=True)
    pid_file = RUN / 'pids.json'
    if pid_file.exists():
        raise RuntimeError('Run stop first; .run/pids.json already exists')
    env = os.environ.copy()
    env.setdefault('SERVER_ADDRESS', '127.0.0.1')
    if (ROOT / '.env').exists():
        for line in (ROOT / '.env').read_text().splitlines():
            if line.strip() and not line.lstrip().startswith('#'):
                key, value = line.split('=', 1)
                env.setdefault(key.strip(), value.strip())
    if not env.get('JWT_SIGNER_KEY'):
        raise RuntimeError('Set JWT_SIGNER_KEY or copy .env.example to .env for local testing')
    env['SPRING_CLOUD_CONFIG_SERVER_NATIVE_SEARCH_LOCATIONS'] = 'file:' + str(ROOT / 'config-server/src/main/resources/config')
    processes = {}
    pids = {}
    # Config Server must be ready before its clients fetch configuration.
    for name, port, path in SERVICES:
        source_jar = ROOT / name / 'target' / f'{name}-0.0.1-SNAPSHOT.jar'
        jar = RUN / source_jar.name
        shutil.copy2(source_jar, jar)
        with (RUN / f'{name}.log').open('w') as log:
            process = subprocess.Popen(['java', '-Xms32m', '-Xmx192m', '-jar', str(jar)],
                                       cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                       start_new_session=True)
        processes[name] = process
        pids[name] = process.pid
        pid_file.write_text(json.dumps(pids))
        if name == 'config-server':
            wait_ready(name, port, path, process)
    for name, port, path in SERVICES[1:]:
        # Gateway has no actuator dependency, so check a public routed endpoint later.
        if name == 'api-gateway':
            continue
        wait_ready(name, port, path, processes[name])
    print('All services ready. Gateway: http://localhost:8080/api/v1', flush=True)

def stop():
    pid_file = RUN / 'pids.json'
    if not pid_file.exists():
        return
    for name, pid in json.loads(pid_file.read_text()).items():
        try:
            # Avoid stopping a different process if an old PID has been reused.
            cmdline = Path(f'/proc/{pid}/cmdline').read_bytes()
            if f'{name}-0.0.1-SNAPSHOT.jar'.encode() in cmdline:
                os.kill(pid, signal.SIGTERM)
        except (ProcessLookupError, FileNotFoundError):
            pass
    pid_file.unlink()

if __name__ == '__main__':
    if sys.argv[1:] == ['start']:
        start()
    elif sys.argv[1:] == ['stop']:
        stop()
    else:
        sys.exit('Usage: python3 scripts/local-services.py start|stop')
