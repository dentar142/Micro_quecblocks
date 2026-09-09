"""Check actual JavaScript-generated calls against runtime signatures."""
import ast
import inspect
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'runtime/starter'))
import easy_api


@unittest.skipUnless(shutil.which('node'), 'Node.js required for live generator audit')
class GeneratedInterfaceTests(unittest.TestCase):
    def test_all_generated_interface_signatures(self):
        subprocess.check_call(
            ['node', str(ROOT / 'tools/audit_builder_interfaces.cjs'), '--test-uart'], cwd=ROOT,
        )
        rows = json.loads(subprocess.check_output(
            ['node', str(ROOT / 'tools/audit_builder_interfaces.cjs'), '--json'],
            text=True, encoding='utf-8', cwd=ROOT,
        ))
        for row in rows:
            if 'code' not in row:
                continue
            with self.subTest(kind=row['kind'], key=row['key'], code=row['code']):
                tree = ast.parse(row['code'])
                self.assertNotIn('invalid or parameterized API block', row['code'])
                for call in ast.walk(tree):
                    if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
                        continue
                    if not isinstance(call.func.value, ast.Name) or call.func.value.id != 'api':
                        continue
                    function = getattr(easy_api, call.func.attr)
                    inspect.signature(function).bind(
                        *([None] * len(call.args)), **{kw.arg: None for kw in call.keywords},
                    )
