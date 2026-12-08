from datetime import datetime

from pydantic import BaseModel


class Connection(BaseModel):
    service: str
    account: str | None
    """Account name on the service (e.g. GitHub login), for display."""
    connected_at: datetime
