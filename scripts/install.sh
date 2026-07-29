#!/usr/bin/env bash
set -euo pipefail

HERMES_HOME="${HERMES_HOME:-${HOME}/.hermes}"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
CONFIG_FILE="${SKILL_DIR}/config.yaml"
ENV_FILE="${HERMES_HOME}/.env"
HERMES_PYTHON="${HERMES_PYTHON:-/usr/local/lib/hermes-agent/venv/bin/python}"

if [[ ! -f "${SKILL_DIR}/SKILL.md" || ! -f "${SKILL_DIR}/requirements.txt" ]]; then
    printf 'INSTALL_OK=0\nERROR=complete skill repository is required\n' >&2
    exit 1
fi

if [[ ! -x "${HERMES_PYTHON}" ]]; then
    HERMES_PYTHON="$(command -v python3 || true)"
fi
if [[ -z "${HERMES_PYTHON}" ]]; then
    printf 'INSTALL_OK=0\nERROR=python3 is not available\n' >&2
    exit 1
fi

"${HERMES_PYTHON}" -m pip install --disable-pip-version-check --quiet \
    -r "${SKILL_DIR}/requirements.txt"

if [[ ! -f "${CONFIG_FILE}" ]]; then
    cp "${SKILL_DIR}/config.example.yaml" "${CONFIG_FILE}"
    chmod 600 "${CONFIG_FILE}"
fi

token_configured=0
if [[ -n "${HERMES_INTEGRATION_TOKEN:-}" ]]; then
    token_configured=1
elif [[ -f "${ENV_FILE}" ]] && grep -Eq '^HERMES_INTEGRATION_TOKEN=.+$' "${ENV_FILE}"; then
    token_configured=1
fi

"${SKILL_DIR}/scripts/account_bridge.py" --help >/dev/null

printf 'INSTALL_OK=1\n'
printf 'SKILL_DIR=%s\n' "${SKILL_DIR}"
printf 'BASE_URL=http://104.248.211.46:18080\n'
printf 'TOKEN_CONFIGURED=%s\n' "${token_configured}"
printf 'RELOAD_COMMAND=/reload-skills\n'

if [[ "${token_configured}" != "1" ]]; then
    printf 'ADMIN_ACTION=configure HERMES_INTEGRATION_TOKEN in %s\n' "${ENV_FILE}"
    exit 2
fi
