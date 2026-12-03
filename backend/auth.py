"""Provider-agnostic OIDC / JWT authentication and RBAC authorization boundary.

Uses PyJWT (`cryptography`) with strict validation of signature, issuer (`iss`),
audience (`aud`), expiry (`exp`), and non-empty subject (`sub`). Never trusts
client-supplied role headers or JSON fields. Fail-closed when required in production.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jwt
from fastapi import HTTPException, Request

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "viewer": frozenset({"forecast:read", "simulation:read_public"}),
    "researcher": frozenset(
        {
            "forecast:read",
            "simulation:read_public",
            "simulation:create",
            "simulation:read_own",
            "simulation:write_own",
            "export:create",
        }
    ),
    "admin": frozenset(
        {
            "forecast:read",
            "simulation:read_public",
            "simulation:create",
            "simulation:read_own",
            "simulation:write_own",
            "simulation:manage_all",
            "export:create",
            "provider:manage",
            "audit:read",
        }
    ),
}

_JWKS_CACHE: dict[str, jwt.PyJWKClient] = {}


@dataclass(frozen=True)
class AuthPrincipal:
    user_id: str
    roles: frozenset[str]
    permissions: frozenset[str]
    authenticated: bool
    issuer: str | None = None

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions


def current_environment() -> str:
    return (os.environ.get("MONSOONVERSE_ENV") or "development").strip().lower()


def is_auth_required() -> bool:
    """Enforce OIDC JWT auth in production, when MONSOONVERSE_AUTH_REQUIRED=true, or when OIDC_ISSUER is set."""
    if current_environment() == "production":
        return True
    explicit = (os.environ.get("MONSOONVERSE_AUTH_REQUIRED") or "").strip().lower()
    if explicit in ("1", "true", "yes", "on"):
        return True
    if explicit in ("0", "false", "no", "off"):
        return False
    return bool((os.environ.get("OIDC_ISSUER") or "").strip())


def _load_static_public_key() -> str | None:
    pem = os.environ.get("OIDC_PUBLIC_KEY_PEM", "").strip()
    if pem:
        return pem.replace("\\n", "\n")
    pem_path = os.environ.get("OIDC_PUBLIC_KEY_PEM_PATH", "").strip()
    if pem_path and Path(pem_path).is_file():
        return Path(pem_path).read_text(encoding="utf-8")
    return None


def _get_jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    client = _JWKS_CACHE.get(jwks_url)
    if client is None:
        client = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=300, timeout=5)
        _JWKS_CACHE[jwks_url] = client
    return client


def _extract_roles_from_claims(payload: dict[str, Any]) -> frozenset[str]:
    claim_path = (os.environ.get("OIDC_ROLES_CLAIM") or "roles").strip()
    node: Any = payload
    for part in claim_path.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            node = None
            break

    raw_roles: list[str] = []
    if isinstance(node, str):
        raw_roles = [r.strip().lower() for r in node.split(",") if r.strip()]
    elif isinstance(node, (list, tuple)):
        raw_roles = [str(r).strip().lower() for r in node if isinstance(r, str) and r.strip()]

    # Only allow recognized server-defined roles; default least-privilege for verified users is 'researcher' or configured default
    default_role = (os.environ.get("OIDC_DEFAULT_ROLE") or "researcher").strip().lower()
    if default_role not in ROLE_PERMISSIONS:
        default_role = "viewer"
    valid = {r for r in raw_roles if r in ROLE_PERMISSIONS}
    if not valid:
        valid = {default_role}
    return frozenset(valid)


def _expand_permissions(roles: frozenset[str]) -> frozenset[str]:
    perms: set[str] = set()
    for role in roles:
        perms.update(ROLE_PERMISSIONS.get(role, ()))
    return frozenset(perms)


def verify_bearer_token(token: str) -> AuthPrincipal:
    issuer = (os.environ.get("OIDC_ISSUER") or "").strip()
    audience = (os.environ.get("OIDC_AUDIENCE") or "").strip()
    jwks_url = (os.environ.get("OIDC_JWKS_URL") or "").strip()
    if not jwks_url and issuer:
        jwks_url = issuer.rstrip("/") + "/.well-known/jwks.json"
    static_pem = _load_static_public_key()
    algorithms = [
        a.strip()
        for a in (os.environ.get("OIDC_ALGORITHMS") or "RS256,ES256").split(",")
        if a.strip()
    ]
    if any(alg.lower().startswith("hs") or alg.lower() == "none" for alg in algorithms):
        raise HTTPException(status_code=503, detail="Unsafe asymmetric OIDC algorithm configuration")

    if not issuer or not audience or (not static_pem and not jwks_url):
        raise HTTPException(
            status_code=503,
            detail="Authentication provider not configured (OIDC_ISSUER, OIDC_AUDIENCE, and key source required)",
        )

    try:
        if static_pem:
            key: Any = static_pem
        else:
            signing_key = _get_jwks_client(jwks_url).get_signing_key_from_jwt(token)
            key = signing_key.key

        payload = jwt.decode(
            token,
            key=key,
            algorithms=algorithms,
            audience=audience,
            issuer=issuer,
            leeway=30,
            options={
                "require": ["sub", "iss", "aud", "exp"],
                "verify_signature": True,
                "verify_iss": True,
                "verify_aud": True,
                "verify_exp": True,
                "verify_nbf": True,
            },
        )
    except HTTPException:
        raise
    except jwt.PyJWKClientConnectionError as exc:
        raise HTTPException(
            status_code=503,
            detail="Authentication key verification temporarily unavailable",
        ) from exc
    except jwt.PyJWKClientError as exc:
        raise HTTPException(
            status_code=401,
            detail="Unknown or invalid signing key",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub.strip() or len(sub.strip()) > 128:
        raise HTTPException(
            status_code=401,
            detail="Token missing valid subject claim",
            headers={"WWW-Authenticate": "Bearer"},
        )

    roles = _extract_roles_from_claims(payload)
    return AuthPrincipal(
        user_id=sub.strip(),
        roles=roles,
        permissions=_expand_permissions(roles),
        authenticated=True,
        issuer=str(payload.get("iss")),
    )


def extract_bearer_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization")
    if not auth_header:
        return None
    parts = auth_header.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=401,
            detail="Malformed Authorization header; expected Bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return parts[1].strip()


def resolve_principal(request: Request, *, require_auth: bool | None = None) -> AuthPrincipal:
    """Resolve authenticated principal from Bearer JWT or explicit local non-production fallback."""
    must_auth = is_auth_required() if require_auth is None else require_auth
    token = extract_bearer_token(request)
    if token is not None:
        return verify_bearer_token(token)

    if must_auth:
        raise HTTPException(
            status_code=401,
            detail="Authentication credentials required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Non-production local development/test fallback explicitly isolated from production
    return AuthPrincipal(
        user_id="anonymous-local",
        roles=frozenset({"researcher"}),
        permissions=ROLE_PERMISSIONS["researcher"],
        authenticated=False,
        issuer=None,
    )


def require_permission(principal: AuthPrincipal, permission: str) -> None:
    if not principal.has_permission(permission):
        raise HTTPException(status_code=403, detail=f"Missing required permission: {permission}")


def ensure_simulation_owner(principal: AuthPrincipal, run_record: dict[str, Any]) -> None:
    """Enforce owner-or-admin authorization before returning or mutating a saved run."""
    if principal.is_admin:
        return
    row_owner = run_record.get("owner_id")
    if row_owner != principal.user_id:
        raise HTTPException(status_code=403, detail="Not authorized to access or modify this simulation run")


def get_auth_status() -> dict[str, Any]:
    issuer = (os.environ.get("OIDC_ISSUER") or "").strip()
    audience = (os.environ.get("OIDC_AUDIENCE") or "").strip()
    has_key = bool(_load_static_public_key() or (os.environ.get("OIDC_JWKS_URL") or "").strip() or issuer)
    return {
        "environment": current_environment(),
        "auth_required": is_auth_required(),
        "oidc_configured": bool(issuer and audience and has_key),
        "issuer": issuer or None,
    }
