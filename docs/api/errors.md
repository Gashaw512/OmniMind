# Errors

The first API slice uses FastAPI's standard JSON error shape (`{"detail": ...}`). Authentication failures return 401; resources outside the authenticated organization return 404 to avoid confirming their existence; request validation failures return 422. A stable shared error envelope and request IDs are planned.

