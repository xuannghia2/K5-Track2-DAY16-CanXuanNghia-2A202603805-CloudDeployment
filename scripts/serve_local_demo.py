"""Offline API demo. No LLM, credentials, cloud or billable API calls."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
os.environ.update({
    'LLM_PROVIDER': 'openai',
    'LLM_MODEL': 'local-demo-no-llm',
    'LLM_API_KEY': 'offline-placeholder-not-a-key',
    'APP_VERSION': 'local-demo',
})
import main
import uvicorn


class OfflineAgent:
    async def ainvoke(self, payload, config=None):
        message = payload['messages'][-1]['content'].lower()
        topic = 'gcp' if any(word in message for word in ('gcp', 'google', 'cloud run')) else 'aws'
        if any(word in message for word in ('secret', 'api key', 'khoa', 'khóa')):
            topic = 'secret'
        main.lookup_lab_topic.invoke({'topic': topic})
        note = {
            'aws': 'Trên AWS, ECR lưu Docker image; ECS điều phối dịch vụ; Fargate cung cấp tài nguyên chạy container; CloudWatch nhận log.\n\nQuy trình: build image → push lên ECR → triển khai ECS Fargate → kiểm tra API và đối chiếu request_id → dọn tài nguyên sau khi lưu bằng chứng.',
            'gcp': 'Trên Google Cloud, Artifact Registry lưu Docker image; Cloud Run chạy container và phục vụ API; Cloud Logging nhận log.\n\nSau khi triển khai, kiểm tra /ready, /version và /chat, rồi đối chiếu request_id trong log. Thu hồi tài nguyên khi hoàn thành lab.',
            'secret': 'Không đưa API key vào mã nguồn, Docker image hoặc log. Giữ key trong file .env trên máy và không commit lên GitHub.\n\nVới AWS, lab mặc định lưu key trong SSM Parameter Store dưới dạng SecureString. ECS inject key khi container khởi động. Với Google Cloud, dùng Secret Manager và cấp quyền đọc cho service account runtime.',
        }[topic]
        return {'messages': [
            SimpleNamespace(type='tool', text=note),
            SimpleNamespace(type='ai', text='' + note),
        ]}


main.build_model = lambda *args: None
main.create_agent = lambda **kwargs: OfflineAgent()
main.app.title = 'Day 16 - OFFLINE DEMO (no real LLM)'
main.app.description = 'Offline demo only. Responses use course notes; no cloud deployment or real LLM calls.'

if __name__ == '__main__':
    print('OFFLINE DEMO: http://127.0.0.1:8080/docs ; press Ctrl+C to stop.', flush=True)
    uvicorn.run(main.app, host='127.0.0.1', port=8080)