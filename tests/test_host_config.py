import unittest
from unittest.mock import patch
from config import load_token, load_proxy

class HostingConfigTests(unittest.TestCase):
    def test_secret_environment_preferred(self):
        with patch.dict('os.environ', {'BOT_TOKEN':'123:example','PROXY_URL':'socks5://localhost:1080'}, clear=True), patch('config.dotenv_values', side_effect=AssertionError('should not read file')):
            self.assertEqual(load_token(), '123:example')
            self.assertEqual(load_proxy(), 'socks5://localhost:1080')
    def test_local_fallback(self):
        with patch.dict('os.environ', {}, clear=True), patch('config.dotenv_values', return_value={'BOT_TOKEN':'123:example', 'PROXY_URL':''}):
            self.assertEqual(load_token(), '123:example')
            self.assertIsNone(load_proxy())
