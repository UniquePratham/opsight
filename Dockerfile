# OpsSight container.
#
# The default image runs generation, validation and reporting with no API key and no model
# download.  Mirage is an optional extra and is never fetched during the build.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    CACTUS_TELEMETRY=0 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

# System libraries required by Chromium.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 \
        libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 \
        libgbm1 libpango-1.0-0 libcairo2 libasound2 fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src
COPY configs ./configs

RUN pip install --upgrade pip \
    && pip install . \
    && python -m playwright install --with-deps chromium

COPY docs ./docs
COPY tests ./tests
COPY scripts ./scripts

RUN mkdir -p datasets reports runs

ENTRYPOINT ["opssight"]
CMD ["--help"]
