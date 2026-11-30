"""Local API contract checks. The LLM is mocked; these are not cloud evidence."""
import sys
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


if __name__ == '__main__':
    unittest.main()