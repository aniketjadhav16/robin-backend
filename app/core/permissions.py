from typing import TypeVar

from app.core.exceptions import NotFoundError

T = TypeVar("T")


def ensure_found(resource: T | None, message: str = "Resource not found") -> T:
    """Ownership is enforced by filtering queries on user_id; a missing row after
    such a filter means either it doesn't exist or it isn't the caller's -- treat
    both as 404 rather than leaking which case it is.
    """
    if resource is None:
        raise NotFoundError(message)
    return resource
