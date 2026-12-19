"""Isolated test identities. Never import from a production composition root."""
import time
from uuid import UUID, uuid4

import jwt

ISSUER = "newerasaas-s02-test"
AUDIENCE = "newerasaas-s02-backend"
REQUIRED = ["sub", "iss", "aud", "iat", "nbf", "exp", "jti"]


class TestIdentity:
    __test__ = False

    def __init__(self, key: bytes):
        if len(key) < 32:
            raise ValueError("Test key must contain at least 32 bytes")
        self._key = key

    def issue(self, actor: UUID, lifetime=600):
        now = int(time.time())
        return jwt.encode({"sub": str(actor), "iss": ISSUER, "aud": AUDIENCE,
                           "iat": now, "nbf": now, "exp": now + lifetime,
                           "jti": str(uuid4())}, self._key, algorithm="HS256")

    def verify(self, token: str):
        try:
            if len(token.encode("utf-8")) > 4096:
                return None
            claims = jwt.decode(token, self._key, algorithms=["HS256"], issuer=ISSUER,
                                audience=AUDIENCE, options={"require": REQUIRED})
            if claims["aud"] != AUDIENCE or claims["iss"] != ISSUER:
                return None
            if any(type(claims[name]) is not int for name in ("iat", "nbf", "exp")):
                return None
            if not (claims["iat"] <= claims["nbf"] < claims["exp"]
                    and claims["exp"] - claims["iat"] <= 600):
                return None
            UUID(claims["jti"])
            return UUID(claims["sub"])
        except (jwt.PyJWTError, ValueError, TypeError, AttributeError):
            return None
