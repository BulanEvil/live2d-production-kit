"""python -m live2dkit COMMAND. Run from the repository root, without installing the project."""
import argparse
import importlib
import json
from pathlib import Path
import subprocess
import sys

from .files import PROFILES


def parser():
    root = argparse.ArgumentParser(prog='python -m live2dkit', description=__doc__)
    cmds = root.add_subparsers(dest='command', required=True)

    def add(name, module, desc, *, output=True):
        p = cmds.add_parser(name, help=desc, description=desc)
        p.set_defaults(module=module)
        if output:
            p.add_argument('--out', type=Path, required=True, help='New output directory')
        return p

    def model(p):
        p.add_argument('model', type=Path, help='Path to the model3.json file')

    def calibration(p):
        group = p.add_mutually_exclusive_group()
        group.add_argument('--calibration', choices=('linear', 'alan-r19', 'bocchi-rc4e'), default='linear')
        group.add_argument('--spec', type=Path, help='Use character.json calibration and optional camera framing')

    def browser(p):
        model(p)
        p.add_argument('--vendor', type=Path, required=True, help='Local Core, PixiJS and adapter folder')
        p.add_argument('--browser', type=Path, help='Chrome/Edge executable (default: Playwright Chromium)')
        calibration(p)
        p.add_argument('--software', action='store_true', help='Use SwiftShader for reproducible captures')

    add('doctor', 'project', 'Show tools and optional dependencies', output=False).add_argument('--editor', type=Path)
    p = add('init', 'project', 'Scaffold an independent character workspace')
    p.add_argument('name', help='A new character identifier')
    p = add('plan', 'geometry', 'Build and check 35 calibrated poses, 9 views and exposure plan')
    p.add_argument('spec', type=Path)
    p = add('retarget', 'retarget', 'Propose per-character corrections from 35 tracked semantic displacements')
    p.add_argument('spec', type=Path)
    p.add_argument('tracks', type=Path)
    p.add_argument('--blend', type=float, default=.35)
    p = add('audit', 'audit', 'Verify the real model file graph and driver consistency', output=False)
    model(p)
    p.add_argument('--profile', choices=PROFILES)
    p.add_argument('--strict', action='store_true', help='Also enforce the production delivery floor')
    p.add_argument('--out', type=Path)
    for cmd, text in [('inputs', 'Extract the locked, owner-only reconstruction subset'),
                      ('rebuild', 'Recreate one locked reference in a fresh workspace')]:
        p = add(cmd, 'reference', text)
        p.add_argument('profile', choices=PROFILES)
        p.add_argument('source', type=Path, help='Release or extracted input directory')
        if cmd == 'rebuild':
            p.add_argument('--editor', type=Path, required=True)
            p.add_argument('--node', type=Path)
            p.add_argument('--modules', type=Path)
            p.add_argument('--from-psd', action='store_true')
    p = add('baseline', 'reference', 'Recreate the locked 28 second pressure input from owner-held sources')
    p.add_argument('profile', choices=PROFILES)
    p.add_argument('source', type=Path)
    p = add('readback', 'editor', 'Open independent copies of PSD2Live and CMO3 and compare axes')
    p.add_argument('project', type=Path)
    p.add_argument('cmo', type=Path)
    p.add_argument('--editor', type=Path, required=True)
    p.add_argument('--profile', choices=PROFILES)
    p = add('rig', 'rig', 'Bind a layered PSD with a calibrated 7 by 5 head and export')
    p.add_argument('spec', type=Path)
    p.add_argument('psd', type=Path)
    p.add_argument('--editor', type=Path, required=True)
    p = add('layers', 'layers', 'Check the editable and binding PSDs against an independent neutral')
    p.add_argument('edit', type=Path)
    p.add_argument('binding', type=Path)
    p.add_argument('neutral', type=Path)
    p.add_argument('--exclude', help='Comma-separated layers to hide only in a neutral reconstruction')
    p = add('preview', 'browser', 'Make a portable offline interactive workbench')
    model(p)
    p.add_argument('--vendor', type=Path, required=True)
    p.add_argument('--before', type=Path)
    calibration(p)
    p = add('probe', 'browser', 'Inspect actual render, triangle winding and expression endpoints')
    browser(p)
    p.add_argument('--stress', action='store_true', help='Also run the 28 second diagnostic sequence')
    p.add_argument('--seams', type=Path, help='Test registered horizontal seams during stress')
    p.add_argument('--drive', type=Path, help='1680 dictionaries at 60 Hz or a dense 28 second linear motion3')
    p.add_argument('--warmup',type=int,default=240,help='Pre-roll physics steps. Use 120 for the archived stress motion')
    p = add('film', 'browser', 'Render fixed-step H.264 from the live model')
    browser(p)
    p.add_argument('--ffmpeg', type=Path, required=True)
    p.add_argument('--shot', choices=('half', 'turn', 'quiet'), default='half')
    p.add_argument('--scale', type=float, default=1.0)
    p.add_argument('--closed', action='store_true')
    for command in ('seal', 'verify'):
        p = add(command, 'project', 'Create a manifest' if command=='seal' else 'Verify a whole tree', output=False)
        p.add_argument('folder', type=Path)
        p.add_argument('manifest', type=Path, help='Detached manifest outside the tree')
    return root


def main():
    args = parser().parse_args()
    try:
        func = getattr(importlib.import_module('.' + args.module, __package__), args.command)
        result = func(args)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 1 if result.get('passed') is False else 0
    except (ValueError, KeyError, TypeError, IndexError, OSError, RuntimeError, ImportError, subprocess.SubprocessError) as exc:
        print(f'{args.command}: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
