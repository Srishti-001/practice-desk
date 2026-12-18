"""Run validation without exposing environment secrets or database exceptions."""
import contextlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

from dotenv import dotenv_values
from sqlalchemy import text
from app.config import load_project_environment
from app.database import create_database_engine

ROOT = Path(__file__).resolve().parents[1]

def redact(value):
    for key, secret in dotenv_values(ROOT / '.env').items():
        if secret and ('KEY' in key or 'PASSWORD' in key or 'SECRET' in key or key == 'DATABASE_URL'):
            value = value.replace(secret, '[REDACTED]')
    value = re.sub(r'postgres(?:ql)?(?:\+\w+)?://[^\s\x27\x22]+', '[DATABASE REDACTED]', value)
    value = re.sub(r'eyJ[A-Za-z0-9_.-]+', '[TOKEN REDACTED]', value)
    return value

def main():
    mode = sys.argv[1]
    logdir = ROOT / 'evaluation' / 'runs'
    logdir.mkdir(exist_ok=True)
    if mode == 'migrate':
        from alembic.config import Config
        from alembic import command
        output = io.StringIO()
        try:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                config = Config('alembic.ini')
                command.upgrade(config, 'head')
            print('MIGRATIONS=PASS')
        except Exception as error:
            print('MIGRATIONS=FAIL:' + type(error).__name__)
            return 1
        return 0
    env = os.environ.copy()
    env['PYTHONUNBUFFERED'] = '1'
    env['GEMINI_API_KEY'] = ''
    engine = None
    schema = 'pd_test_' + uuid.uuid4().hex
    if mode == 'postgres':
        engine = create_database_engine(os.environ['DATABASE_URL'])
        with engine.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        env['TEST_DATABASE_URL'] = os.environ['DATABASE_URL']
        env['PRACTICE_DESK_DB_SCHEMA'] = schema
    try:
        with (logdir / f'{mode}-latest.txt').open('w', encoding='utf-8') as log:
            process = subprocess.Popen([sys.executable, '-m', 'pytest', '-v', '-rP', '--tb=short', *sys.argv[2:]],
                                       env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in process.stdout:
                safe = redact(line)
                log.write(safe)
                log.flush()
                print(safe, end='', flush=True)
            return process.wait()
    finally:
        if engine is not None:
            with engine.begin() as conn:
                conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            engine.dispose()

if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as error:
        print('VALIDATION_ERROR=' + type(error).__name__)
        sys.exit(1)
