import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parent


class PinTests(unittest.TestCase):
    def case(self, name, failures):
        run = subprocess.run(['./miolab', 'examples/demo.eprj3', f'examples/{name}.h', '--json'],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run.returncode, int(bool(failures)), run.stderr)
        rows = json.loads(run.stdout)['checks']
        self.assertEqual(len(rows), 8)
        self.assertEqual([r['macro'] for r in rows if not r['ok']], failures)
        return {r['macro']: r for r in rows}

    def test_ok(self):
        self.assertEqual(self.case('ok', [])['LCD_CLK']['pads'], ['U5.3'])

    def test_wrong(self):
        row = self.case('wrong', ['BTN_LEFT'])['BTN_LEFT']
        self.assertEqual((row['expected'], row['actual']), (0, 8))

    def test_missing(self):
        self.assertIsNone(self.case('missing', ['LCD_CLK'])['LCD_CLK']['actual'])


if __name__ == '__main__':
    unittest.main()
