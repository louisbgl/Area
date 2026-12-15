from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class Connection(BaseModel):
    service: str
    account: str | None
    """Account name on the service (e.g. GitHub login), for display."""
    connected_at: datetime
    status: Literal["connected", "broken"] = "connected"


class CompleteRequest(BaseModel):
    state: str
    code: str
    """Both from the query string the server sent the browser back with."""
