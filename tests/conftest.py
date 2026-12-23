import os
import secrets

from cryptography.fernet import Fernet

os.environ["SECRET"] = Fernet.generate_key().decode()
os.environ["OPS_TOKEN"] = secrets.token_urlsafe()
os.environ["ENABLE_EVAL_HOOKS"] = "true"
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "postgresql+asyncpg://localhost/ndr_test"
)
os.environ.pop("TMS_KEY", None)
