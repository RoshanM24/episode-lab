"""Conservative export hygiene. Never use pattern matching as a secret store."""
import re

PATTERNS = [
    re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)'),
    re.compile(r'(?:AKIA|ASIA)[A-Z0-9]{16}|(?:gh[pousr]_|github_pat_|sk-|xox[baprs]-)[A-Za-z0-9_-]{12,}'),
    re.compile(r'(?i)\b(?:bearer|basic)\s+[a-z0-9._~+/=-]{6,}'),
    re.compile(r'(?i)\b(?:\w+://)[^\s/]+:[^\s/]+@[^\s]+'),
    re.compile(r'(?i)(?<!\S)\S*\?(?:\S*&)?(?:x-amz-\w+|signature|token|key|password)=[^\s]*'),
    re.compile(r"""(?i)\b(?:aws[_-]?)?(?:access[_-]?key(?:[_-]?id)?|secret(?:[_-]?access)?[_-]?key|api[_-]?key|(?:session|access|refresh)?[_-]?token|password|passwd|client[_-]?secret|private[_-]?key|secret|authorization)\b["']?\s*[:=]\s*[^\r\n]+"""),
]


SENSITIVE_FIELD = re.compile(
    r'(?i)^(?:aws_)?(?:access_key_id|secret_access_key|session_token|secret|password|'
    r'client[_-]?secret|passwd|api[_-]?key|private[_-]?key|token|authorization|access_token|refresh_token)$'
)


def redact(value):
    if isinstance(value, dict):
        return {redact(k):('[redacted]' if SENSITIVE_FIELD.fullmatch(str(k)) else redact(v))
                for k,v in value.items()}
    if isinstance(value, (list,tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        for pattern in PATTERNS:
            value=pattern.sub('[redacted]',value)
    return value
