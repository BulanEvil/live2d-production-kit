"""Local PSD2Live 3.6.7 sessions with isolated state and an explicit object/axis comparison."""
import csv
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError, HTTPError
from urllib.request import ProxyHandler, Request, build_opener
import uuid

from .files import ROOT, check_file, digest, new_dir, profile, reject, write


class Editor:
    """No saved credentials, shared editor profiles or user-selected network targets."""

    def __init__(self, exe):
        self.exe = check_file(exe)
        self.handle = None
        self.sequence = 0
        self.http = build_opener(ProxyHandler({}))

    def __enter__(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        self.url = f'http://127.0.0.1:{port}/mcp'
        self.folder = tempfile.TemporaryDirectory(prefix='l2kit-')
        secret = secrets.token_urlsafe(32)
        self.headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream',
                        'Authorization': 'Bearer ' + secret}
        keep = {'SYSTEMROOT', 'WINDIR', 'PATH', 'TEMP', 'TMP', 'LOCALAPPDATA', 'APPDATA',
                'USERPROFILE', 'HOMEDRIVE', 'HOMEPATH', 'PROGRAMFILES', 'PROGRAMFILES(X86)',
                'PROGRAMDATA', 'SYSTEMDRIVE', 'COMSPEC', 'LANG', 'PATHEXT'}
        try:
            self.handle = subprocess.Popen(
                [self.exe, 'mcp', '--profile', 'full', '--store', self.folder.name,
                 '--port', str(port), '--token', secret],
                cwd=self.folder.name, env={k: v for k, v in os.environ.items() if k.upper() in keep},
                stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            for _ in range(90):
                if self.handle.poll() is not None:
                    raise RuntimeError('PSD2Live exited before initialization')
                try:
                    self.rpc('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {},
                                            'clientInfo': {'name': 'live2dkit', 'version': '1'}})
                    self.rpc('notifications/initialized', {}, notify=True)
                    return self
                except HTTPError:
                    raise
                except (URLError, ConnectionError):
                    time.sleep(.25)
            raise TimeoutError('no answer from isolated editor')
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_):
        if self.handle and self.handle.poll() is None:
            self.handle.terminate()
            try:
                self.handle.wait(15)
            except subprocess.TimeoutExpired:
                self.handle.kill()
                self.handle.wait()
        self.folder.cleanup()

    def rpc(self, method, params, notify=False):
        self.sequence += 1
        msg = {'jsonrpc': '2.0', 'method': method, 'params': params}
        if not notify:
            msg['id'] = self.sequence
        request = Request(self.url, json.dumps(msg, allow_nan=False).encode(), self.headers)
        with self.http.open(request, timeout=240) as stream:
            session = stream.headers.get('Mcp-Session-Id')
            if session:
                self.headers.update({'Mcp-Session-Id': session, 'MCP-Protocol-Version': '2025-03-26'})
            content = stream.read().decode('utf-8')
        if notify:
            return
        if content.startswith(('data:', 'event:')):
            content = next(s[5:] for s in content.splitlines() if s.startswith('data:'))
        response = json.loads(content)
        if 'error' in response or response['id'] != self.sequence:
            raise RuntimeError(f'MCP {method}: {response.get("error", "unexpected response")}')
        return response['result']

    def call(self, name, /, **kwargs):
        reply = self.rpc('tools/call', {'name': name, 'arguments': {'request': kwargs}})
        if reply.get('isError'):
            raise RuntimeError(f'{name}: {str(reply.get("content"))[:750]}')
        result = reply.get('structuredContent')
        if result is None:
            result = json.loads(reply['content'][0]['text'])
        if not result.get('ok', True):
            raise RuntimeError(f'{name}: {str(result)[:750]}')
        return result['data']

    def change(self, name, /, **kwargs):
        current = self.call('workspace_inspect', scope='project')
        data = self.call(name, request_id=uuid.uuid4().hex, state=current['state'],
                         project_id=current['project_id'], **kwargs)
        if isinstance(data, dict) and 'terminal' in data and 'id' in data:
            for _ in range(40):
                if data['terminal']:
                    if data['status'] != 'completed':
                        raise RuntimeError(f'{name}: {str(data)[:500]}')
                    break
                data = self.call('job_wait', id=data['id'], timeout_ms=30000)
            else:
                raise TimeoutError(name)
        return data

    def all(self, scope):
        data = []
        while True:
            items = self.call('workspace_inspect', scope=scope, limit=64, offset=len(data))['items']
            if data and items and data[0] == items[0]:
                raise RuntimeError(f'repeated page: {scope}')
            data.extend(items)
            if len(items) < 64:
                return data


def snapshot(exe, file, cmo=False):
    with tempfile.TemporaryDirectory(prefix='l2kit-read-') as tmp, Editor(exe) as studio:
        copy = shutil.copyfile(file, Path(tmp) / file.name)
        studio.change('project_import_cmo3' if cmo else 'project_open',
                      path=str(copy), **({'mode': 'new'} if cmo else {}))
        objects = studio.all('objects')
        params = {p['id']: [p[k] for k in ('min', 'default', 'max')] for p in studio.all('parameters')}
        axes = {}
        for obj in objects:
            name = obj['target']
            grid = obj.get('axes')
            if grid is None:
                grid = studio.call('workspace_inspect', scope='objects', target=name).get('axes', {})
            for param, vals in grid.items():
                axes[name + '/' + param] = sorted(round(v, 4) for v in vals)
        used = {k.split('/')[-1] for k in axes}
        return {'sha256': digest(file), 'objects': sorted(o['target'] for o in objects),
                'parameters': params, 'axes': axes, 'unbound': sorted(params.keys() - used),
                'undeclared': sorted(used - params.keys())}


def differences(left, right):
    return sorted(k for k in set(left) | set(right) if left.get(k) != right.get(k))


def readback(args):
    project, cmo = map(check_file, (args.project, args.cmo))
    out = new_dir(args.out, project.parent, cmo.parent)
    a = snapshot(args.editor, project)
    write(out / 'project.json', a)
    b = snapshot(args.editor, cmo, True)
    write(out / 'cmo3.json', b)
    diff = {key: differences(a[key], b[key]) for key in ('parameters', 'axes')}
    diff['objects'] = sorted(set(a['objects']) ^ set(b['objects']))
    for name, data in [('project', a), ('cmo3', b)]:
        for k in ('unbound', 'undeclared'):
            diff[f'{name}_{k}'] = data[k]
    if args.profile:
        expected = profile(args.profile)['reference']
        base = ROOT / 'profiles' / args.profile
        with (base / 'axes.csv').open(encoding='utf-8') as fp:
            wanted = {r['object'] + '/' + r['parameter']: sorted(round(float(v), 4) for v in r['keys'].split())
                      for r in csv.DictReader(fp)}
        with (base / 'parameters.csv').open(encoding='utf-8') as fp:
            params = {r['parameter']: [float(r[k]) for k in ('min', 'default', 'max')] for r in csv.DictReader(fp)}
        diff['reference_axes'] = differences(a['axes'], wanted)
        diff['reference_parameters'] = differences(a['parameters'], params)
        if len(a['objects']) != expected['objects']:
            diff['reference_objects'] = [len(a['objects']), expected['objects']]
    report = {'passed': not any(diff.values()) and bool(a['axes']), 'objects': len(a['objects']),
              'parameters': len(a['parameters']), 'bindings': len(a['axes']), 'differences': diff,
              'scope': 'PSD2Live import, parameter ranges and keys at four decimals only'}
    write(out / 'readback.json', report)
    return report
