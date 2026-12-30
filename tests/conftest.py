import os

test_url = os.environ.get("OMNIMIND_TEST_DATABASE_URL")
if test_url:
    os.environ.setdefault("OMNIMIND_DATABASE_URL", test_url)
    os.environ.setdefault(
        "OMNIMIND_BOOTSTRAP_DATABASE_URL",
        os.environ.get("OMNIMIND_TEST_BOOTSTRAP_DATABASE_URL", ""),
    )
    os.environ.setdefault(
        "OMNIMIND_API_KEY_PEPPER", "integration-only-pepper-value-32-bytes-minimum"
    )
    os.environ.setdefault("OMNIMIND_BOOTSTRAP_API_KEY", "integration-only-bootstrap-credential")
    os.environ.setdefault("OMNIMIND_ENVIRONMENT", "test")
