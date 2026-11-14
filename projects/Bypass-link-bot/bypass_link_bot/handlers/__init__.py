"""Handlers registry for URL bypassers."""

from typing import List
from bypass_link_bot.handlers.base import BaseHandler
from bypass_link_bot.handlers.params import ParameterExtractorHandler
from bypass_link_bot.handlers.linkvertise import LinkvertiseHandler
from bypass_link_bot.handlers.adfly import AdFlyHandler
from bypass_link_bot.handlers.ouo import OuoHandler
from bypass_link_bot.handlers.social_unlock import SocialUnlockHandler
from bypass_link_bot.handlers.adlinkfly import AdLinkFlyHandler
from bypass_link_bot.handlers.multi_step import MultiStepAdHandler
from bypass_link_bot.handlers.file_hosters import FileHosterHandler
from bypass_link_bot.handlers.generic import GenericRedirectHandler

ALL_HANDLERS: List[BaseHandler] = [
    ParameterExtractorHandler(),
    LinkvertiseHandler(),
    AdFlyHandler(),
    OuoHandler(),
    SocialUnlockHandler(),
    AdLinkFlyHandler(),
    MultiStepAdHandler(),
    FileHosterHandler(),
    GenericRedirectHandler(),
]

# Ensure sorted by priority descending
ALL_HANDLERS.sort(key=lambda h: h.priority, reverse=True)

__all__ = [
    "BaseHandler",
    "ParameterExtractorHandler",
    "LinkvertiseHandler",
    "AdFlyHandler",
    "OuoHandler",
    "SocialUnlockHandler",
    "AdLinkFlyHandler",
    "MultiStepAdHandler",
    "FileHosterHandler",
    "GenericRedirectHandler",
    "ALL_HANDLERS",
]
