"""Custom Scrapy middleware."""

from __future__ import annotations

import time
from collections import defaultdict

from scrapy import signals
from scrapy.exceptions import IgnoreRequest


class RateLimitMiddleware:
    """Per-domain rate limiter respecting Retry-After headers."""

    def __init__(self) -> None:
        self._last_request: dict[str, float] = defaultdict(float)

    @classmethod
    def from_crawler(cls, crawler):
        ext = cls()
        crawler.signals.connect(ext.spider_opened, signal=signals.spider_opened)
        return ext

    def spider_opened(self, spider):
        spider.logger.info("RateLimitMiddleware active")

    def process_response(self, request, response, spider):
        if response.status == 429:
            retry_after = int(response.headers.get("Retry-After", b"60"))
            spider.logger.warning(
                f"Rate limited by {request.url}, sleeping {retry_after}s"
            )
            time.sleep(retry_after)
            request.dont_filter = True
            return request
        return response
