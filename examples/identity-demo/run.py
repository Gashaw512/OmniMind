"""Start, run, and remove the local OmniMind identity demo with Docker Compose."""

from __future__ import annotations

import base64
import json
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEMO = Path(__file__).resolve().parent
PROJECT = "omnimind-identity-demo"
ISSUER = "http://keycloak:8080/realms/omnimind-demo"
KEYCLOAK_HOST_URL = "http://127.0.0.1:8081"
API_HOST_URL = "http://127.0.0.1:8000"
CLIENT_ID = "omnimind-demo-client"
AUDIENCE = "omnimind-api"
TELLER_ID = "11111111-1111-4111-8111-111111111111"
LOAN_OFFICER_ID = "22222222-2222-4222-8222-222222222222"
SEARCH_QUERY = "identity demo operating policies account verification"
DOCUMENTS = ("branch-policy.md", "loan-policy.md")
REQUIRED_USER_TOKEN_CLAIMS = frozenset({"iss", "sub", "aud", "exp", "nbf", "azp"})


class DemoError(RuntimeError):
    """An expected, safe-to-display demo failure."""


def _environment(providers: list[dict[str, Any]]) -> dict[str, str]:
    return {
        "OMNIMIND_ADMIN_PASSWORD": secrets.token_urlsafe(32),
        "OMNIMIND_MIGRATION_PASSWORD": secrets.token_urlsafe(32),
        "OMNIMIND_RUNTIME_PASSWORD": secrets.token_urlsafe(32),
        "OMNIMIND_BOOTSTRAP_DB_PASSWORD": secrets.token_urlsafe(32),
        "OMNIMIND_TEST_DB_PASSWORD": secrets.token_urlsafe(32),
        "OMNIMIND_WORKER_DB_PASSWORD": secrets.token_urlsafe(32),
        "OMNIMIND_BOOTSTRAP_API_KEY": secrets.token_urlsafe(48),
        "OMNIMIND_API_KEY_PEPPER": secrets.token_urlsafe(48),
        "OMNIMIND_DEMO_KEYCLOAK_ADMIN_PASSWORD": secrets.token_urlsafe(32),
        "OMNIMIND_USER_IDENTITY_ALLOW_HTTP_IN_DEVELOPMENT": "true",
        "OMNIMIND_USER_IDENTITY_PROVIDERS": json.dumps(providers, separators=(",", ":")),
    }


def _write_env(path: Path, values: dict[str, str]) -> None:
    path.write_text(
        "\n".join(f"{key}='{value}'" for key, value in values.items()) + "\n",
        encoding="utf-8",
    )
    try:
        path.chmod(0o600)
    except OSError:
        pass


def _compose_args(env_file: Path) -> list[str]:
    return [
        "docker",
        "compose",
        "--env-file",
        str(env_file),
        "--project-name",
        PROJECT,
        "-f",
        "docker-compose.yml",
        "-f",
        "docker-compose.dev.yml",
        "-f",
        "examples/identity-demo/compose.yaml",
    ]


def _print_output(label: str, output: str, *, line_limit: int = 300) -> None:
    if not output.strip():
        return
    lines = output.rstrip().splitlines()
    omitted = max(0, len(lines) - line_limit)
    print(f"--- {label} ---", file=sys.stderr)
    if omitted:
        print(f"[{omitted} earlier lines omitted]", file=sys.stderr)
    print("\n".join(lines[-line_limit:]), file=sys.stderr)


def _show_compose_diagnostics(env_file: Path) -> None:
    print("--- Docker Compose service status (including stopped services) ---", file=sys.stderr)
    status = _compose(env_file, "ps", "--all", check=False)
    _print_output("service status", status.stdout)
    _print_output("service status errors", status.stderr)

    print("--- Docker Compose service logs (last 150 lines per service) ---", file=sys.stderr)
    logs = _compose(
        env_file,
        "logs",
        "--no-color",
        "--timestamps",
        "--tail",
        "150",
        "postgres",
        "redis",
        "migrate",
        "api",
        "worker",
        "keycloak",
        check=False,
    )
    _print_output("service logs", logs.stdout)
    _print_output("service log errors", logs.stderr)


def _show_api_logs(env_file: Path) -> None:
    """Print API logs on scenario failures; requests and credentials are not logged by the API."""
    logs = _compose(
        env_file,
        "logs",
        "--no-color",
        "--timestamps",
        "--tail",
        "100",
        "api",
        check=False,
    )
    _print_output("sanitized API logs", logs.stdout)
    _print_output("API log errors", logs.stderr)


def _compose(env_file: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(
            [*_compose_args(env_file), *args],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise DemoError("Docker Compose is required to run this demo") from exc
    if check and result.returncode:
        print(
            f"Docker Compose command failed with exit {result.returncode}: {' '.join(args)}",
            file=sys.stderr,
        )
        _print_output("Docker Compose stdout", result.stdout)
        _print_output("Docker Compose stderr", result.stderr)
        if args and args[0] in {"up", "build", "run"}:
            _show_compose_diagnostics(env_file)
        raise DemoError(f"Docker Compose {args[0]} failed (exit {result.returncode})")
    return result


def _check_compose_version() -> None:
    try:
        result = subprocess.run(
            ["docker", "compose", "version", "--short"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        raise DemoError("Install Docker Compose v2.24.4 or later to run this demo") from exc
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", result.stdout)
    if match is None or tuple(map(int, match.groups())) < (2, 24, 4):
        raise DemoError("Docker Compose v2.24.4 or later is required for safe port overrides")


def _request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: float = 10,
) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            status_code = response.status
    except urllib.error.HTTPError as exc:
        status_code = exc.code
        raw = exc.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, {}
    try:
        payload = json.loads(raw) if raw else {}
    except (json.JSONDecodeError, UnicodeDecodeError):
        payload = {}
    return status_code, payload if isinstance(payload, dict) else {}


def _wait_for(url: str, *, issuer: str | None = None, timeout: int = 150) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status_code, body = _request("GET", url, timeout=2)
        if status_code == 200 and (issuer is None or body.get("issuer") == issuer):
            return
        if status_code == 200 and issuer is not None:
            raise DemoError(
                "Keycloak discovery issuer differs from the configured canonical issuer"
            )
        time.sleep(1)
    raise DemoError(f"Service did not become ready: {url.rsplit('/', 1)[-1]}")


def _api(
    method: str,
    path: str,
    *,
    api_key: str | None = None,
    user_token: str | None = None,
    payload: dict[str, Any] | None = None,
    upload: tuple[str, bytes] | None = None,
) -> tuple[int, dict[str, Any]]:
    headers: dict[str, str] = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if user_token is not None:
        headers["X-OmniMind-User-Token"] = user_token
    body: bytes | None = None
    if upload is not None:
        filename, content = upload
        boundary = f"omnimind-demo-{uuid.uuid4().hex}"
        body = (
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                "Content-Type: text/markdown\r\n\r\n"
            ).encode()
            + content
            + f"\r\n--{boundary}--\r\n".encode()
        )
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    elif payload is not None:
        body = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    return _request(method, f"{API_HOST_URL}{path}", headers=headers, body=body)


def _token_claims(access_token: str) -> dict[str, Any]:
    """Read claim names for demo diagnostics; the API remains the trust boundary."""
    try:
        encoded_claims = access_token.split(".")[1]
        claims = json.loads(
            base64.urlsafe_b64decode(encoded_claims + "=" * (-len(encoded_claims) % 4))
        )
    except (IndexError, ValueError, json.JSONDecodeError):
        raise DemoError("Keycloak returned a token without a readable claims payload") from None
    if not isinstance(claims, dict):
        raise DemoError("Keycloak returned a token with an invalid claims payload")
    missing_claims = sorted(REQUIRED_USER_TOKEN_CLAIMS - claims.keys())
    if missing_claims:
        raise DemoError(
            "Keycloak access token is missing required claim(s): " + ", ".join(missing_claims)
        )
    return claims


def _token(username: str, password: str) -> tuple[str, int]:
    body = urllib.parse.urlencode(
        {
            "grant_type": "password",
            "client_id": CLIENT_ID,
            "username": username,
            "password": password,
        }
    ).encode()
    status_code, response = _request(
        "POST",
        f"{KEYCLOAK_HOST_URL}/realms/omnimind-demo/protocol/openid-connect/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        body=body,
    )
    access_token = response.get("access_token")
    if status_code != 200 or not isinstance(access_token, str):
        raise DemoError(f"Keycloak did not issue a token for the fake {username} user")
    claims = _token_claims(access_token)
    try:
        expires_at = int(claims["exp"])
    except (TypeError, ValueError):
        raise DemoError("Keycloak returned a token with an invalid expiry claim") from None
    return access_token, expires_at


def _run_migration_command(env_file: Path, *args: str) -> str:
    result = _compose(
        env_file,
        "run",
        "--rm",
        "-T",
        "--no-deps",
        "migrate",
        *args,
    )
    return result.stdout.strip()


def _audit_rows(env_file: Path, organization_id: str) -> list[dict[str, Any]]:
    output = _run_migration_command(
        env_file,
        "python",
        "/demo/identity-demo/ops.py",
        "audit",
        "--organization-id",
        organization_id,
    )
    try:
        rows = json.loads(output)
    except json.JSONDecodeError:
        raise DemoError("Audit query did not return the expected safe JSON summary") from None
    if not isinstance(rows, list):
        raise DemoError("Audit query did not return a decision list")
    return rows


def _has_audit(rows: list[dict[str, Any]], action: str, user_id: str | None, reason: str) -> bool:
    return any(
        row.get("action") == action
        and row.get("user_id") == user_id
        and row.get("reason_code") == reason
        for row in rows
    )


def _search(api_key: str, token: str | None) -> tuple[int, set[str]]:
    status_code, document_ids, _ = _search_diagnostic(api_key, token)
    return status_code, document_ids


def _search_diagnostic(api_key: str, token: str | None) -> tuple[int, set[str], dict[str, str]]:
    status_code, body = _api(
        "POST",
        "/v1/retrieval/search",
        api_key=api_key,
        user_token=token,
        payload={"query": SEARCH_QUERY, "limit": 10},
    )
    results = body.get("results", []) if isinstance(body, dict) else []
    document_ids = {
        str(result["document_id"])
        for result in results
        if isinstance(result, dict) and "document_id" in result
    }
    error = body.get("error", {}) if isinstance(body, dict) else {}
    message = error.get("message") if isinstance(error, dict) else None
    code = error.get("code") if isinstance(error, dict) else None
    request_id = body.get("request_id") if isinstance(body, dict) else None
    diagnostic = {
        name: value[:128]
        for name, value in (
            ("code", code),
            ("message", message),
            ("request_id", request_id),
        )
        if isinstance(value, str)
    }
    return status_code, document_ids, diagnostic


def _search_failure(
    label: str, status_code: int, actual: set[str], expected: set[str]
) -> DemoError:
    return DemoError(
        f"{label} expected HTTP 200 and {len(expected)} distinct policy documents; "
        f"received HTTP {status_code} and {len(actual)} distinct documents "
        f"({len(expected - actual)} missing, {len(actual - expected)} unexpected)"
    )


def _valid_user_search(
    env_file: Path,
    organization_id: str,
    api_key: str,
    username: str,
    password: str,
    expected_documents: set[str],
) -> tuple[str, int, set[str]]:
    """Issue a short-lived token immediately before using it in the demo."""
    token, _ = _token(username, password)
    status_code, document_ids, diagnostic = _search_diagnostic(api_key, token)
    if status_code != 200 or document_ids != expected_documents:
        try:
            decisions = _audit_rows(env_file, organization_id)
        except DemoError:
            reason = "unavailable"
        else:
            rejected = [row for row in decisions if row.get("action") == "user_identity.rejected"]
            reason_value = rejected[-1].get("reason_code") if rejected else None
            reason = reason_value if isinstance(reason_value, str) else "no rejection record"
        raise _search_failure(
            f"Valid {username} search ({diagnostic}; identity_reason={reason})",
            status_code,
            document_ids,
            expected_documents,
        )
    return token, status_code, document_ids


def _print_check(number: int, label: str, expected: str, actual: str) -> None:
    print(f"{number}. {label}\n   Expected: {expected}\n   Actual:   {actual}")


def _scenario(env_file: Path, environment: dict[str, str]) -> None:
    _wait_for(
        f"{KEYCLOAK_HOST_URL}/realms/omnimind-demo/.well-known/openid-configuration", issuer=ISSUER
    )
    _wait_for(f"{API_HOST_URL}/v1/ready")

    slug = f"identity-demo-{uuid.uuid4().hex[:8]}"
    # Bootstrap uses its dedicated header rather than the normal application key.
    bootstrap_key = environment["OMNIMIND_BOOTSTRAP_API_KEY"]
    status_code, created = _request(
        "POST",
        f"{API_HOST_URL}/v1/organizations",
        headers={
            "X-OmniMind-Bootstrap-Key": bootstrap_key,
            "Content-Type": "application/json",
        },
        body=json.dumps(
            {
                "name": "Fictional Bank Identity Demo",
                "slug": slug,
                "owner_email": "demo-owner@example.test",
                "owner_name": "Demo Owner",
            }
        ).encode(),
    )
    if status_code != 201:
        raise DemoError(f"Organization bootstrap failed with HTTP {status_code}")
    organization_id = created["organization"]["id"]
    api_key = created["api_key"]
    application_id = created["application_id"]

    status_code, workspace = _api(
        "POST",
        "/v1/workspaces",
        api_key=api_key,
        payload={"name": "Retail and Lending", "slug": "retail-lending"},
    )
    if status_code != 201:
        raise DemoError(f"Workspace creation failed with HTTP {status_code}")
    status_code, knowledge_base = _api(
        "POST",
        "/v1/knowledge-bases",
        api_key=api_key,
        payload={
            "name": "Fictional Bank Policies",
            "description": "Fake policy text for identity verification only.",
            "workspace_id": workspace["id"],
        },
    )
    if status_code != 201:
        raise DemoError(f"Knowledge-base creation failed with HTTP {status_code}")

    seed_output = _run_migration_command(
        env_file,
        "python",
        "/demo/identity-demo/ops.py",
        "seed-users",
        "--organization-id",
        organization_id,
    )
    try:
        users = json.loads(seed_output)
    except json.JSONDecodeError:
        raise DemoError("Fake user seeding did not return user IDs") from None
    if users != {"teller_user_id": TELLER_ID, "loan_officer_user_id": LOAN_OFFICER_ID}:
        raise DemoError("Fake user seeding returned unexpected identities")

    provider = [
        {
            "organization_id": organization_id,
            "issuer": ISSUER,
            "audience": AUDIENCE,
            "jwks_url": f"{ISSUER}/protocol/openid-connect/certs",
            "clients": {CLIENT_ID: application_id},
        }
    ]
    environment["OMNIMIND_USER_IDENTITY_PROVIDERS"] = json.dumps(provider, separators=(",", ":"))
    _write_env(env_file, environment)

    for user_id, subject in ((TELLER_ID, TELLER_ID), (LOAN_OFFICER_ID, LOAN_OFFICER_ID)):
        _run_migration_command(
            env_file,
            "python",
            "/demo/scripts/manage_user_identity.py",
            "link",
            "--organization-id",
            organization_id,
            "--user-id",
            user_id,
            "--issuer",
            ISSUER,
            "--subject",
            subject,
        )

    _compose(env_file, "up", "-d", "--no-deps", "--force-recreate", "api")
    _wait_for(f"{API_HOST_URL}/v1/ready")

    document_ids: set[str] = set()
    for filename in DOCUMENTS:
        content = (DEMO / "documents" / filename).read_bytes()
        status_code, uploaded = _api(
            "POST",
            f"/v1/knowledge-bases/{knowledge_base['id']}/documents",
            api_key=api_key,
            upload=(filename, content),
        )
        if status_code != 202:
            raise DemoError(f"Upload for {filename} failed with HTTP {status_code}")
        document_id = str(uploaded["id"])
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            status_code, document = _api("GET", f"/v1/documents/{document_id}", api_key=api_key)
            if status_code == 200 and document.get("status") == "completed":
                document_ids.add(document_id)
                break
            if status_code != 200 or document.get("status") == "failed":
                raise DemoError(f"Ingestion failed for {filename}")
            time.sleep(1)
        else:
            raise DemoError(f"Timed out waiting for ingestion of {filename}")
    if len(document_ids) != len(DOCUMENTS):
        raise DemoError("Not all fake policy documents were indexed")

    realm = json.loads((DEMO / "realm" / "omnimind-demo-realm.json").read_text(encoding="utf-8"))
    credential_by_username = {
        user["username"]: user["credentials"][0]["value"] for user in realm["users"]
    }
    teller_token, teller_status, teller_documents = _valid_user_search(
        env_file,
        organization_id,
        api_key,
        "teller",
        credential_by_username["teller"],
        document_ids,
    )

    forged_parts = teller_token.split(".")
    signature = forged_parts[2]
    forged_parts[2] = ("A" if signature[0] != "A" else "B") + signature[1:]
    forged_token = ".".join(forged_parts)
    forged_status, _ = _search(api_key, forged_token)

    loan_token, loan_status, loan_documents = _valid_user_search(
        env_file,
        organization_id,
        api_key,
        "loan-officer",
        credential_by_username["loan-officer"],
        document_ids,
    )

    expired_token, expires_at = _token("loan-officer", credential_by_username["loan-officer"])
    time.sleep(max(0, expires_at - int(time.time()) + 1))
    expired_status, _ = _search(api_key, expired_token)

    _run_migration_command(
        env_file,
        "python",
        "/demo/scripts/manage_user_identity.py",
        "disable",
        "--organization-id",
        organization_id,
        "--user-id",
        TELLER_ID,
    )
    disabled_token, _ = _token("teller", credential_by_username["teller"])
    disabled_status, _ = _search(api_key, disabled_token)

    no_token_status, no_token_documents = _search(api_key, None)

    decisions = _audit_rows(env_file, organization_id)
    checks = [
        (
            1,
            "Valid teller token",
            "HTTP 200; identity accepted and audited",
            teller_status == 200
            and _has_audit(decisions, "user_identity.accepted", TELLER_ID, "verified"),
            f"HTTP {teller_status}; audit verified",
        ),
        (
            2,
            "Valid loan-officer token",
            "HTTP 200; identity accepted and audited",
            loan_status == 200
            and _has_audit(decisions, "user_identity.accepted", LOAN_OFFICER_ID, "verified"),
            f"HTTP {loan_status}; audit verified",
        ),
        (
            3,
            "Forged token",
            "HTTP 401; audit reason signature_invalid",
            forged_status == 401
            and _has_audit(decisions, "user_identity.rejected", None, "signature_invalid"),
            f"HTTP {forged_status}; audit signature_invalid",
        ),
        (
            4,
            "Expired token",
            "HTTP 401; audit reason token_expired",
            expired_status == 401
            and _has_audit(decisions, "user_identity.rejected", None, "token_expired"),
            f"HTTP {expired_status}; audit token_expired",
        ),
        (
            5,
            "Disabled teller on the next request",
            "HTTP 401; audit reason user_inactive",
            disabled_status == 401
            and _has_audit(decisions, "user_identity.rejected", TELLER_ID, "user_inactive"),
            f"HTTP {disabled_status}; audit user_inactive",
        ),
        (
            6,
            "No user token",
            f"HTTP 200; current key-only behavior and {len(document_ids)} results",
            no_token_status == 200 and no_token_documents == document_ids,
            f"HTTP {no_token_status}; {len(no_token_documents)} results",
        ),
    ]
    for number, label, expected, passed, actual in checks:
        _print_check(number, label, expected, actual)
        if not passed:
            raise DemoError(f"Identity scenario {number} did not match its expected result")
    print("Both users see the same documents because document permissions are not built yet.")
    print("All identity demo scenarios passed.")


def up() -> int:
    _check_compose_version()
    with tempfile.TemporaryDirectory(prefix="omnimind-identity-demo-") as temporary:
        env_file = Path(temporary) / "demo.env"
        environment = _environment([])
        _write_env(env_file, environment)
        existing = _compose(env_file, "ps", "--all", "--quiet", check=False)
        if existing.returncode == 0 and existing.stdout.strip():
            raise DemoError(
                "Demo services already exist; run `python examples/identity-demo/run.py down` first"
            )
        try:
            print(
                "Building and starting isolated PostgreSQL, Redis, API, worker, "
                "and Keycloak services..."
            )
            _compose(env_file, "up", "--detach", "--build")
            _scenario(env_file, environment)
        except BaseException:
            try:
                _show_api_logs(env_file)
            except Exception as diagnostic_error:
                print(
                    "API log collection failed "
                    f"({type(diagnostic_error).__name__}); continuing cleanup.",
                    file=sys.stderr,
                )
            try:
                cleanup = _compose(env_file, "down", "--volumes", "--remove-orphans", check=False)
            except Exception as cleanup_error:
                print(
                    "Identity demo cleanup could not run "
                    f"({type(cleanup_error).__name__}); the CI cleanup step will retry.",
                    file=sys.stderr,
                )
            else:
                if cleanup.returncode:
                    print(
                        f"Identity demo cleanup failed with exit {cleanup.returncode}; "
                        "the CI cleanup step will retry.",
                        file=sys.stderr,
                    )
                    _print_output("cleanup stdout", cleanup.stdout)
                    _print_output("cleanup stderr", cleanup.stderr)
            raise
    return 0


def down() -> int:
    _check_compose_version()
    with tempfile.TemporaryDirectory(prefix="omnimind-identity-demo-down-") as temporary:
        env_file = Path(temporary) / "demo.env"
        _write_env(env_file, _environment([]))
        _compose(env_file, "down", "--volumes", "--remove-orphans", check=False)
    print("Removed the identity demo containers, network, and named volumes.")
    return 0


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in {"up", "down"}:
        print("Usage: python examples/identity-demo/run.py [up|down]", file=sys.stderr)
        return 2
    try:
        return up() if sys.argv[1] == "up" else down()
    except DemoError as exc:
        print(f"Identity demo failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
