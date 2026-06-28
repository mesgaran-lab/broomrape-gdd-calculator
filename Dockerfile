FROM python:3.11-slim

# System deps for OCR, PDF processing, and Playwright
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    poppler-utils \
    libmagic1 \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Playwright browser (Chromium only)
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers
ENV PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1

COPY . .

RUN pip install --no-cache-dir -e .

# Create document storage directory
RUN mkdir -p /app/documents

# Non-root user
RUN useradd -m hpid && chown -R hpid:hpid /app
USER hpid

EXPOSE 8000

CMD ["uvicorn", "hpid.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
