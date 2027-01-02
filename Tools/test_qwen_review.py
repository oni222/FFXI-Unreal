"""Exercise the review client with temporary sources and a simulated Ollama service."""
from tempfile import TemporaryDirectory
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qwen_review as qr


class TestSourceText(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        for directory in qr.ALLOWED:
            (self.tmp / directory).mkdir(parents=True)
        (self.tmp / 'Content/Python/good.py').write_text('x = 1')
        (self.tmp / 'Tools/bad.py').write_text('api_key = "example"')

    def test_source_text_allows_py_files(self):
        result = qr.source_text(self.tmp, ['Content/Python/good.py'])
        self.assertIn('FILE Content/Python/good.py', result)

    def test_source_text_rejects_secret_files(self):
        with self.assertRaises(ValueError):
            qr.source_text(self.tmp, ['Tools/bad.py'])

    def test_source_text_rejects_traversal(self):
        for name in ('../outside.py','Config/DefaultEngine.ini','Tools/.hidden.py',
                     'Saved/pair.json',str(self.tmp / 'Content/Python/good.py')):
            with self.subTest(name=name), self.assertRaises(ValueError):
                qr.source_text(self.tmp, [name])

    def test_large_sources_rejected(self):
        (self.tmp / 'Tools/large.py').write_bytes(b'X' * (qr.MAX_INPUT + 1))
        with self.assertRaises(ValueError):
            qr.source_text(self.tmp, ['Tools/large.py'])

    def test_redirects_rejected(self):
        with self.assertRaises(ValueError):
            qr.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://example.invalid')


class TestAsk(unittest.TestCase):
    def test_ask_endpoint_model_and_truncation(self):
        good = {'model': qr.MODEL, 'done': True,
                'done_reason': 'stop', 'message': {'content': 'ok'}}
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(good).encode()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        opener = MagicMock()
        opener.open.return_value = mock_resp
        with patch('urllib.request.build_opener', return_value=opener):
            self.assertEqual(qr.ask('task', 'src'), 'ok')
        req = opener.open.call_args[0][0]
        self.assertEqual('http://127.0.0.1:21434/api/chat', req.full_url)
        self.assertEqual(qr.MODEL, json.loads(req.data)['model'])
        truncated = {**good, 'done_reason': 'length'}
        mock_resp.read.return_value = json.dumps(truncated).encode()
        with patch('urllib.request.build_opener', return_value=opener):
            with self.assertRaises(ValueError):
                qr.ask('task', 'src')


if __name__ == "__main__":
    unittest.main()
