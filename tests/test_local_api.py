"""Local API contract checks. The LLM is mocked; these are not cloud evidence."""
import sys
from datetime import datetime, timezone
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
from fastapi.testclient import TestClient
import main


class LocalApiTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict('os.environ', {
            'LLM_PROVIDER': 'openai', 'LLM_MODEL': 'gpt-4.1-mini',
            'LLM_API_KEY': 'local-test-placeholder', 'APP_VERSION': 'local-test',
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.agent = SimpleNamespace(ainvoke=AsyncMock())
        self.model_patch = patch.object(main, 'build_model', return_value=object())
        self.agent_patch = patch.object(main, 'create_agent', return_value=self.agent)
        self.model_patch.start()
        self.agent_patch.start()
        self.addCleanup(self.model_patch.stop)
        self.addCleanup(self.agent_patch.stop)
        self.client = self.enterContext(TestClient(main.app))

    def test_health_and_version(self):
        for path in ('/healthz', '/ready'):
            self.assertEqual(self.client.get(path).json(), {'status': 'ok'})
        self.assertEqual(self.client.get('/version').json(), {
            'version': 'local-test', 'provider': 'openai', 'model': 'gpt-4.1-mini',
        })

    def test_chat_matches_response_and_log_request_id(self):
        self.agent.ainvoke.return_value = {'messages': [
            SimpleNamespace(type='tool', text='course notes'),
            SimpleNamespace(type='ai', text='  Local mock answer  '),
        ]}
        with self.assertLogs('uvicorn.error', level='INFO') as logs:
            response = self.client.post('/chat', json={'message': 'Explain Fargate'})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['reply'], 'Local mock answer')
        self.assertRegex(body['request_id'], r'^[0-9a-f]{32}$')
        self.assertIn('request_id=' + body['request_id'], '\n'.join(logs.output))
        self.assertIn('version=local-test', '\n'.join(logs.output))
        self.assertIn('tool_calls=1', '\n'.join(logs.output))
        self.assertEqual(body['model'], 'gpt-4.1-mini')

    def test_invalid_messages_never_call_provider(self):
        for payload in ({}, {'message': '  '}, {'message': 'x' * 1201}):
            self.assertEqual(self.client.post('/chat', json=payload).status_code, 422)
        self.agent.ainvoke.assert_not_called()

    def test_provider_failure_returns_trace_without_secret(self):
        self.agent.ainvoke.side_effect = RuntimeError('local-test-placeholder')
        with self.assertLogs('uvicorn.error', level='WARNING') as logs:
            response = self.client.post('/chat', json={'message': 'hello'})
        self.assertEqual(response.status_code, 502)
        detail = response.json()['detail']
        self.assertEqual(detail['message'], 'Chat provider unavailable')
        self.assertIn('request_id=' + detail['request_id'], '\n'.join(logs.output))
        self.assertNotIn('local-test-placeholder', response.text + '\n'.join(logs.output))

    def test_empty_provider_reply_is_failure(self):
        self.agent.ainvoke.return_value = {'messages': [SimpleNamespace(type='ai', text=' ')]}
        with self.assertLogs('uvicorn.error', level='WARNING'):
            self.assertEqual(self.client.post('/chat', json={'message': 'hello'}).status_code, 502)


    def test_clock_uses_vietnam_timezone_and_rolls_date_without_llm(self):
        with patch.object(main, 'datetime', wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 11, 30, 20, 5, 6, tzinfo=timezone.utc)
            with self.assertLogs('uvicorn.error', level='INFO') as logs:
                response = self.client.post('/chat', json={'message': 'Bây giờ là mấy giờ ở Việt Nam?'})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn('03:05:06', body['reply'])
        self.assertIn('01/12/2026', body['reply'])
        self.assertIn('UTC+7', body['reply'])
        self.assertIn('request_id=' + body['request_id'], '\n'.join(logs.output))
        self.assertIn('tool_calls=1', '\n'.join(logs.output))
        self.agent.ainvoke.assert_not_called()

    def test_clock_reads_fresh_time_each_request(self):
        with patch.object(main, 'datetime', wraps=datetime) as clock:
            clock.now.side_effect = [
                datetime(2026, 11, 30, 10, 0, 1, tzinfo=timezone.utc),
                datetime(2026, 11, 30, 10, 1, 2, tzinfo=timezone.utc),
            ]
            first = self.client.post('/chat', json={'message': 'mấy giờ rồi'}).json()
            second = self.client.post('/chat', json={'message': 'mấy giờ rồi'}).json()
        self.assertIn('17:00:01', first['reply'])
        self.assertIn('17:01:02', second['reply'])
        self.agent.ainvoke.assert_not_called()

    def test_time_related_advice_still_uses_llm(self):
        self.agent.ainvoke.return_value = {'messages': [SimpleNamespace(type='ai', text='General scheduling advice')]}
        response = self.client.post('/chat', json={'message': 'Tôi nên deploy lúc mấy giờ?'})
        self.assertEqual(response.json()['reply'], 'General scheduling advice')
        self.agent.ainvoke.assert_awaited_once()


if __name__ == '__main__':
    unittest.main()