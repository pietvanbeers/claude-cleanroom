# Pinned. Update the digest and the version together after checking them.
FROM mcr.microsoft.com/devcontainers/python:3.13@sha256:5bbf05ac5b550e812a3f7fb3c35c5e99131567f24fdb3e2d29525e5e1c6972a2
ARG CLAUDE_VERSION=2.1.345
ENV DISABLE_AUTOUPDATER=1

# Firewall tooling (the yarn repo in the base image can break apt-get update)
RUN rm -f /etc/apt/sources.list.d/yarn.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends iptables ipset dnsutils \
 && rm -rf /var/lib/apt/lists/*

COPY init-firewall.sh /usr/local/bin/init-firewall.sh
COPY allowed-domains.txt /etc/allowed-domains.txt

# No general sudo: vscode may only (re)apply the firewall
RUN chmod 755 /usr/local/bin/init-firewall.sh \
 && chmod 644 /etc/allowed-domains.txt \
 && rm -f /etc/sudoers.d/vscode \
 && echo 'vscode ALL=(root) NOPASSWD: /usr/local/bin/init-firewall.sh' > /etc/sudoers.d/firewall \
 && chmod 440 /etc/sudoers.d/firewall

# Own virtualenv and Claude config folder, outside the shared project folder
ENV VIRTUAL_ENV=/home/vscode/.venv
ENV PATH=/home/vscode/.venv/bin:/home/vscode/.local/bin:$PATH
RUN su vscode -c "python -m venv /home/vscode/.venv && mkdir -p /home/vscode/.claude"

# Claude Code (native installer), for the vscode user
RUN su vscode -c "curl -fsSL https://claude.ai/install.sh | bash -s $CLAUDE_VERSION"
