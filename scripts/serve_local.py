"""Run the actual Day16 chatbot locally using the ignored .env configuration."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'app'))
from read_key import api_key, load_settings, model_settings

settings = load_settings(ROOT / '.env')
provider, model = model_settings(settings)
key = api_key(settings, provider)
os.environ.update(LLM_PROVIDER=provider, LLM_MODEL=model, LLM_API_KEY=key, APP_VERSION='local-live')

if __name__ == '__main__':
    import uvicorn
    print(f'LIVE CHAT: http://127.0.0.1:8080/ | provider={provider} model={model}', flush=True)
    uvicorn.run('main:app', host='127.0.0.1', port=8080)