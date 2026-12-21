# Builds the image that runs the Second Opinion API.
#
#   docker build -t second-opinion .

FROM python:3.12-slim

# XGBoost needs this system library.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# The libraries are installed before the code is copied. Docker keeps each
# step as a layer, so a code change does not install the libraries again.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY second_opinion ./second_opinion

# Do not run as root. If the API is broken into, the attacker gets less.
RUN useradd --create-home appuser && mkdir models && chown appuser models
USER appuser

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

# Docker asks the API every 30 seconds whether it is still alive.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["uvicorn", "second_opinion.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
