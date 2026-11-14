"""
OSINT Toolkit - Open Source Intelligence Gathering Suite
A modular, high-performance intelligence gathering framework and CLI.
"""

__version__ = "1.0.0"
__author__ = "Antigravity OSINT Team"

from osint.bot import OsintTelegramBot, build_application, run_bot
from osint.classifier import TargetClassifier, TargetType
from osint.crypto_recon import CryptoRecon
from osint.mac_recon import MacRecon
from osint.reporter import ConsoleReporter, ReportExporter
from osint.scanner import OsintScanner, ScanResult
from osint.security_score import SecurityPostureResult, SecurityScorer
from osint.web_recon import WebRecon

__all__ = [
    "TargetClassifier",
    "TargetType",
    "OsintScanner",
    "ScanResult",
    "ConsoleReporter",
    "ReportExporter",
    "MacRecon",
    "CryptoRecon",
    "WebRecon",
    "SecurityScorer",
    "SecurityPostureResult",
    "OsintTelegramBot",
    "build_application",
    "run_bot",
]
