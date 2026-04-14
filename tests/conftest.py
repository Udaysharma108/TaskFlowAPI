"""
tests/conftest.py
──────────────────
Global pytest configuration.
Sets environment variables before Django loads so tests don't require Redis.
"""
import os

# Ensure tests use LocMemCache — Redis not needed in CI or local test runs
os.environ.setdefault("REDIS_URL", "")
os.environ.setdefault("DEBUG", "True")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-testing-only")
os.environ.setdefault("DB_ENGINE", "django.db.backends.sqlite3")
