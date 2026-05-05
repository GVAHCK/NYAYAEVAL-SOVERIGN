# Security features disabled for prototype demo
from typing import NamedTuple


class AuthenticationError(Exception):
    """Raised when authentication fails."""
    pass


class TokenPayload(NamedTuple):
    """Token payload structure."""
    sub: str


def verify_token(token: str) -> TokenPayload:
    """
    Verify JWT token.
    
    Note: Authentication is disabled for prototype demo.
    This stub returns a default payload.
    """
    # For prototype: all tokens are valid
    return TokenPayload(sub="demo-user")
