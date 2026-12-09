import json
import os
import unittest
from unittest.mock import patch
from vanman_v2.worker import generate


class GeminiProbeBudgetTests(unittest.TestCase):
    def test_small_output_budget_is_sent_to_gemini(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self):
                return json.dumps({"candidates":[{"content":{"parts":[{"text":"OK"}]}}]}).encode()

        with patch.dict(os.environ, {"GEMINI_API_KEY":"unit-test-key","GEMINI_MODEL":"gemini-2.5-flash"}):
            with patch("urllib.request.urlopen", return_value=FakeResponse()) as mocked:
                generate("Maina-AI Business Profile", "Connectivity only", max_attempts=1,
                         max_retry_delay=0, max_output_tokens=64)
        payload = json.loads(mocked.call_args.args[0].data)
        self.assertEqual(payload["generationConfig"]["maxOutputTokens"], 64)


if __name__ == "__main__":
    unittest.main()
