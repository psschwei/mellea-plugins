"""Retry with backoff plugin for Mellea.

This plugin automatically retries failed requests with exponential backoff,
improving reliability when dealing with transient errors like rate limits and timeouts.
"""

from retry_with_backoff.config import RetryConfig
from retry_with_backoff.plugin import RetryPlugin, retry_with_backoff

__all__ = ["RetryConfig", "RetryPlugin", "retry_with_backoff"]
