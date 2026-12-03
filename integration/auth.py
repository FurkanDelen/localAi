# integration/auth.py
# API key authentication middleware for LAN access.
# Used ONLY when INTEGRATION_MODE=lan (Android app on same WiFi).
# localhost-only mode bypasses this entirely.

import logging
import sys
from pathlib import Path
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import API_KEY, INTEGRATION_MODE

logger = logging.getLogger(__name__)

# Endpoints that never require authentication
PUBLIC_ENDPOINTS = {"/health", "/docs", "/openapi.json", "/redoc"}


class APIKeyMiddleware(BaseHTTPMiddleware):
    """
    Middleware that enforces API key authentication when INTEGRATION_MODE=lan.
    In local mode, this middleware is installed but passes all requests through.

    Android app must include header:
        X-API-Key: <your key>
    or query parameter:
        ?api_key=<your key>
    """

    async def dispatch(self, request: Request, call_next):
        # OPTIONS preflight must always pass through for CORS to work
        if request.method == "OPTIONS":
            return await call_next(request)

        # Local mode — no auth needed
        if INTEGRATION_MODE == "local":
            return await call_next(request)

        # Public endpoints always pass through
        if request.url.path in PUBLIC_ENDPOINTS:
            return await call_next(request)

        # LAN mode — require API key
        if not API_KEY:
            logger.error("INTEGRATION_MODE=lan but AI_API_KEY is not set. Refusing request.")
            return JSONResponse(
                status_code=503,
                content={"detail": "Server misconfigured: AI_API_KEY not set for LAN mode."}
            )

        # Check header first, then query param
        provided_key = (
            request.headers.get("X-API-Key")
            or request.query_params.get("api_key")
        )

        if not provided_key:
            logger.warning("Rejected unauthenticated request from %s to %s",
                           request.client.host if request.client else "unknown",
                           request.url.path)
            return JSONResponse(
                status_code=401,
                content={"detail": "Authentication required. Provide X-API-Key header."}
            )

        # Constant-time comparison to prevent timing attacks
        import hmac
        if not hmac.compare_digest(provided_key, API_KEY):
            logger.warning("Rejected invalid API key from %s",
                           request.client.host if request.client else "unknown")
            return JSONResponse(
                status_code=403,
                content={"detail": "Invalid API key."}
            )

        return await call_next(request)


def validate_startup_config():
    """
    Called at server startup. Validates that LAN mode is not enabled
    without a proper API key. Raises if misconfigured.
    """
    if INTEGRATION_MODE == "lan":
        if not API_KEY or len(API_KEY) < 16:
            raise RuntimeError(
                "INTEGRATION_MODE=lan requires AI_API_KEY to be set "
                "to a strong random value (min 16 chars). "
                "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
            )
        logger.info("LAN integration mode active. API key authentication enabled.")
    else:
        logger.info("Local-only mode active. No external access permitted.")