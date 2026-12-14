"""The HTTP client routes use to call third-party services."""

from collections.abc import AsyncIterator
from typing import Annotated

import httpx2
from fastapi import Depends


async def get_http() -> AsyncIterator[httpx2.AsyncClient]:
    """One client per request. The timeout keeps a slow provider from hanging the request.
    Tests override this dependency with a fake provider."""
    async with httpx2.AsyncClient(timeout=10) as client:
        yield client


HttpClient = Annotated[httpx2.AsyncClient, Depends(get_http)]
