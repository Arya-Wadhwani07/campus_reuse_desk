# Official Nous Research Hermes v0.22.7, linux/amd64.
FROM docker.io/nousresearch/hermes-agent@sha256:a86ace4d4177485ce136c1160ad65a641211268e733e7ea6078fe6761bacb06e

USER root
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv

# Build bytecode once for the pinned worker runtime. Each isolated worker imports these packages.
RUN hermes_site_packages="$(/opt/hermes/.venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')" \
    && /opt/hermes/.venv/bin/python -m compileall -q -j 4 \
        -x '/opt/hermes/tools/python-[^/]+/' \
        /opt/hermes/*.py /opt/hermes/agent /opt/hermes/hermes_cli \
        /opt/hermes/tools /opt/hermes/plugins "$hermes_site_packages"

ENV HERMES_HOME=/opt/capstone-hermes \
    HERMES_WRITE_SAFE_ROOT=/opt/capstone-hermes \
    HOME=/opt/capstone-hermes \
    UV_PROJECT_ENVIRONMENT=/opt/capstone/.venv \
    UV_PYTHON_INSTALL_DIR=/opt/capstone/python \
    UV_LINK_MODE=copy \
    VIRTUAL_ENV=/opt/capstone/.venv

WORKDIR /opt/capstone
COPY pyproject.toml uv.lock README.md ./
COPY src/ ./src/
COPY policies/documents-v1.json ./policies/
COPY fixtures/campus/v1/campus.json ./fixtures/campus/v1/
RUN uv sync --locked --no-dev --no-editable --python 3.12 \
    && /opt/capstone/.venv/bin/python -c 'from campus_reuse_desk.console.routes import ROOT; assert (ROOT / "templates/sign_in.html").is_file() and (ROOT / "static/vendor/htmx.min.js").is_file()' \
    && install -d -o 10000 -g 10000 /opt/capstone-hermes
COPY --chown=10000:10000 deploy/hermes/config.yaml /opt/capstone-hermes/config.yaml
COPY --chown=10000:10000 deploy/hermes/plugins/campus_reuse_desk_checkpoint/ /opt/capstone-hermes/plugins/campus_reuse_desk_checkpoint/
COPY deploy/hermes/run_planning.py /opt/capstone/hermes-runner/run_planning.py
COPY deploy/hermes/plugins/campus_reuse_planning/ /opt/capstone/hermes-runner/plugins/campus_reuse_planning/
COPY deploy/hermes/check_toolset.py /opt/capstone/check_toolset.py

USER 10000:10000
RUN PYTHONPATH=/opt/hermes /opt/hermes/.venv/bin/python /opt/capstone/check_toolset.py

ENTRYPOINT ["/opt/capstone/.venv/bin/python", "-m", "campus_reuse_desk"]
CMD []
