"""Data models for Bypass Link Bot."""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class HopInfo(BaseModel):
    """Information regarding a single hop in the resolution chain."""
    step: int = Field(..., description="Step index (1-based)")
    handler: str = Field(..., description="Name of handler that processed this hop")
    source_url: str = Field(..., description="Source URL before this hop")
    target_url: str = Field(..., description="Target URL resolved by this hop")
    status_code: Optional[int] = Field(None, description="HTTP status code if applicable")
    duration_ms: float = Field(..., description="Resolution duration in milliseconds")


class BypassResult(BaseModel):
    """Overall result of a bypass attempt."""
    success: bool = Field(..., description="Whether bypass succeeded")
    original_url: str = Field(..., description="Input URL")
    destination_url: str = Field(..., description="Final resolved destination URL")
    total_hops: int = Field(0, description="Total number of hops traversed")
    total_duration_ms: float = Field(0.0, description="Total time taken in milliseconds")
    hops: List[HopInfo] = Field(default_factory=list, description="Step-by-step resolution hops")
    error: Optional[str] = Field(None, description="Error message if failed")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Extracted metadata (title, file info, etc.)")


class BypassRequest(BaseModel):
    """Request payload for bypass API."""
    url: str = Field(..., description="Shortened or ad-protected URL to bypass")
    max_hops: int = Field(default=8, ge=1, le=20, description="Maximum number of hops")
    timeout: float = Field(default=15.0, ge=1.0, le=60.0, description="Per-hop timeout in seconds")


class ShortenRequest(BaseModel):
    """Request payload for shorten API."""
    url: str = Field(..., description="Destination URL to shorten cleanly")
    service: str = Field(default="tinyurl", description="Shortening provider (tinyurl, isgd)")


class ShortenResult(BaseModel):
    """Result of link shortening."""
    success: bool = Field(..., description="Whether shortening succeeded")
    original_url: str = Field(..., description="Original long URL")
    short_url: str = Field(..., description="Generated short URL")
    service: str = Field(..., description="Provider used")
    error: Optional[str] = Field(None, description="Error details if failed")
