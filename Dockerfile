# syntax=docker/dockerfile:1.7
# ==============================================================================
# Multi-Target Dockerfile for vkas0812-sys/ba-vrp (Fixed-Station BA-VRP)
# Targets:
#   - solver : Slim C++17 (11 pre-compiled engines) + Python 3.12 CLI (~400 MB)
#   - app    : Interactive Web App (http://localhost:8501) wrapping C++17 engines
#   - verify : Full Q1 Artifact Verification (solver + Lean 4 v4.36.0 + audits)
#   - thesis : Complete Thesis Build Environment (verify + Pandoc + XeLaTeX)
# ==============================================================================

ARG PYTHON_VERSION=3.12
ARG LEAN_VERSION=v4.36.0

# ------------------------------------------------------------------------------
# TARGET 1: solver — Slim native C++17 engines + Python OR stack
# ------------------------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim AS solver

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

RUN apt-get update -qq \
    && apt-get install -y -qq --no-install-recommends \
       build-essential \
       make \
       ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# Install Python solver dependencies first for optimal Docker layer caching
COPY experiments/ba_vrp_benchmark/requirements.txt /tmp/solver-requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /tmp/solver-requirements.txt \
    && rm -f /tmp/solver-requirements.txt

# Copy experiment engines, data, and validators, then pre-compile all 11 C++17 binaries/.so
COPY experiments/ ./experiments/
RUN make -C experiments/ba_vrp_benchmark build \
    && make -C experiments/full_operational_vrp_benchmark build-fast

CMD ["bash"]

# ------------------------------------------------------------------------------
# TARGET 2: app — Interactive Web App for defense committee & industry partners
# ------------------------------------------------------------------------------
FROM solver AS app

COPY app/ ./app/
COPY lean/BaVrpProofs.lean ./lean/BaVrpProofs.lean
COPY doc/references/ ./doc/references/
COPY scripts/audit_references/ ./scripts/audit_references/

# Run web server as non-root user for container security
RUN useradd --create-home --shell /bin/bash bavrp \
    && chown -R bavrp:bavrp /workspace
USER bavrp

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:8501/api/health', timeout=3)" || exit 1

CMD ["python3", "-m", "app.server", "--host", "0.0.0.0", "--port", "8501"]

# ------------------------------------------------------------------------------
# TARGET 3: verify — Q1 Reproducibility Artifact (C++17 + Lean 4 v4.36.0 + Audits)
# ------------------------------------------------------------------------------
FROM solver AS verify

ARG LEAN_VERSION
ARG TARGETARCH

RUN apt-get update -qq \
    && apt-get install -y -qq --no-install-recommends \
       curl \
       zstd \
    && rm -rf /var/lib/apt/lists/* \
    && LEAN_SUFFIX=$([ "${TARGETARCH}" = "arm64" ] && echo "linux_aarch64" || echo "linux") \
    && mkdir -p /opt/lean4 \
    && curl -fsSL "https://github.com/leanprover/lean4/releases/download/${LEAN_VERSION}/lean-${LEAN_VERSION#v}-${LEAN_SUFFIX}.tar.zst" \
       | tar --zstd -xf - -C /opt/lean4 --strip-components=1

ENV PATH="/opt/lean4/bin:${PATH}"

COPY lean/ ./lean/
COPY doc/references/ ./doc/references/
COPY doc/paper1/ ./doc/paper1/
COPY doc/thesis/ ./doc/thesis/
COPY scripts/ ./scripts/
COPY app/ ./app/
COPY docker/ ./docker/
COPY README.md AGENTS.md AI_POLICY.md CITATION.cff ./

RUN chmod +x /workspace/docker/verify_all.sh

EXPOSE 8501

CMD ["/workspace/docker/verify_all.sh"]

# ------------------------------------------------------------------------------
# TARGET 4: thesis — Optional full Word (.docx) + XeLaTeX (.pdf) thesis builder
# ------------------------------------------------------------------------------
FROM verify AS thesis

COPY doc/thesis/scripts/requirements.txt /tmp/thesis-requirements.txt
COPY scripts/audit_references/requirements.txt /tmp/ref-requirements.txt

RUN pip install --no-cache-dir -r /tmp/thesis-requirements.txt -r /tmp/ref-requirements.txt \
    && rm -f /tmp/thesis-requirements.txt /tmp/ref-requirements.txt \
    && apt-get update -qq \
    && apt-get install -y -qq --no-install-recommends \
       pandoc \
       texlive-xetex \
       texlive-latex-recommended \
       texlive-latex-extra \
       texlive-fonts-recommended \
       lmodern \
       fonts-liberation \
       fonts-dejavu-core \
       poppler-utils \
    && rm -rf /var/lib/apt/lists/*

COPY .agents/ ./.agents/

CMD ["bash", "-lc", "make -C doc/thesis all && python3 scripts/verify_consistency.py --require-rendered"]
