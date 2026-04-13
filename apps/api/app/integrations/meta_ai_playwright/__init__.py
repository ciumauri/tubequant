"""Fornecedor opcional Meta.ai (Playwright). Fase 0: port + factory + no-op."""

from app.integrations.meta_ai_playwright.factory import get_meta_ai_generation_port
from app.integrations.meta_ai_playwright.null_adapter import NullMetaAiAdapter
from app.integrations.meta_ai_playwright.playwright_adapter import MetaAiPlaywrightAdapter
from app.integrations.meta_ai_playwright.port import MetaAiGenerationPort, MetaStorageSink
from app.integrations.meta_ai_playwright.storage_sink import TubequantMetaStorageSink
from app.integrations.meta_ai_playwright.types import ResultadoMetaAi

__all__ = [
    "MetaAiGenerationPort",
    "MetaAiPlaywrightAdapter",
    "MetaStorageSink",
    "NullMetaAiAdapter",
    "ResultadoMetaAi",
    "TubequantMetaStorageSink",
    "get_meta_ai_generation_port",
]
