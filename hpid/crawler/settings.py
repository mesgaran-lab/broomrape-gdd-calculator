"""Scrapy project settings."""

from hpid.config import settings as app_settings

BOT_NAME = "hpid_crawler"
SPIDER_MODULES = ["hpid.crawler.spiders"]
NEWSPIDER_MODULE = "hpid.crawler.spiders"

# ── Politeness ────────────────────────────────────────────────────────────────
USER_AGENT = app_settings.crawler_user_agent
ROBOTSTXT_OBEY = True
DOWNLOAD_DELAY = app_settings.crawler_delay
RANDOMIZE_DOWNLOAD_DELAY = True
CONCURRENT_REQUESTS = app_settings.crawler_concurrency
CONCURRENT_REQUESTS_PER_DOMAIN = 2
DOWNLOAD_TIMEOUT = app_settings.crawler_timeout
COOKIES_ENABLED = True
REDIRECT_ENABLED = True
REDIRECT_MAX_TIMES = 5

# ── Retry ─────────────────────────────────────────────────────────────────────
RETRY_ENABLED = True
RETRY_TIMES = 3
RETRY_HTTP_CODES = [500, 502, 503, 504, 522, 524, 408, 429]

# ── Middleware ────────────────────────────────────────────────────────────────
DOWNLOADER_MIDDLEWARES = {
    "scrapy.downloadermiddlewares.retry.RetryMiddleware": 90,
    "scrapy.downloadermiddlewares.redirect.RedirectMiddleware": 600,
    "hpid.crawler.middlewares.RateLimitMiddleware": 610,
}

ITEM_PIPELINES = {
    "hpid.crawler.pipelines.DocumentPipeline": 100,
    "hpid.crawler.pipelines.DatabasePipeline": 200,
}

# ── Playwright (for JS-heavy sites) ──────────────────────────────────────────
DOWNLOAD_HANDLERS = {
    "http":  "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
    "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
}
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
PLAYWRIGHT_BROWSER_TYPE = "chromium"
PLAYWRIGHT_LAUNCH_OPTIONS = {
    "headless": True,
    "args": ["--no-sandbox", "--disable-dev-shm-usage"],
    "executable_path": "/opt/pw-browsers/chromium",
}
PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT = 30_000

# ── Caching ───────────────────────────────────────────────────────────────────
HTTPCACHE_ENABLED = False   # disable for production; enable during dev
HTTPCACHE_EXPIRATION_SECS = 86400
HTTPCACHE_DIR = ".scrapy/httpcache"

# ── Storage ───────────────────────────────────────────────────────────────────
FILES_STORE = str(app_settings.local_documents_root)
FILES_EXPIRES = 0  # never expire; we manage versions manually

LOG_LEVEL = "INFO"
