"""Local browser verification server; does not change the saved provider settings."""
import os
os.environ['GEMINI_API_KEY'] = ''
os.environ['CORS_ALLOWED_ORIGINS'] = 'http://127.0.0.1:5174'
os.environ['WORKER_IN_API_PROCESS'] = 'false'
import uvicorn
if __name__ == '__main__':
    uvicorn.run('app.main:app', host='127.0.0.1', port=8002)
