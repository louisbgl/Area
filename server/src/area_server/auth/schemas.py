from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, SecretStr


class Credentials(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)
    """Never shown in logs or reprs."""


class ConfirmRequest(BaseModel):
    token: str
    """Token from the confirmation email."""


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - a token type, not a secret
    expires_in: int
    """Seconds until `access_token` expires."""


class User(BaseModel):
    id: UUID
    email: EmailStr
    confirmed: bool
    created_at: datetime


class StartRequest(BaseModel):
    redirect_uri: str
    """Where the server sends the browser back at the end of the flow
    (web URL or mobile deep link). Must be in the server allow list."""


class AuthorizeUrl(BaseModel):
    authorize_url: str
    """Open this URL in a browser to start the provider's flow."""


class ExchangeRequest(BaseModel):
    code: str
    """One-time code the server put in `redirect_uri` after an OIDC login."""
