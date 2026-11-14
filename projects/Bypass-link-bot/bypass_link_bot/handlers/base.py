"""Base interface for URL bypass handlers."""

from abc import ABC, abstractmethod
from typing import Optional, List
import httpx


class BaseHandler(ABC):
    """Abstract base handler for resolving shortened or protected URLs."""

    name: str = "BaseHandler"
    priority: int = 10  # Higher value = checked first
    supported_domains: List[str] = []

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Return True if this handler knows how to process the given URL."""
        pass

    @abstractmethod
    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        """Attempt to bypass the URL and return the next target URL.
        
        Returns:
            The resolved target URL string if successful, or None if bypass failed.
        """
        pass
