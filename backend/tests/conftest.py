import os
import tempfile

# must be set before the app is imported; tests use a throw-away SQLite file, never your MySQL data
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(tempfile.gettempdir(), "discodeal_test.db"))
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-1234567890")
os.environ["UPLOAD_DIR"] = "uploads_test"
os.environ["SCRAPER_SCHEDULER"] = "false"
os.environ["SCRAPER_ALLOW_LOCAL"] = "true"
