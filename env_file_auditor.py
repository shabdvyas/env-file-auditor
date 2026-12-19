"""Environment (.env) file auditor.

Parses .env content and reports problems WITHOUT ever printing secret
values: duplicate keys, missing required variables, placeholder values,
bad naming, unquoted spaces and values that look like real secrets
committed by mistake.
"""
import re
from dataclasses import dataclass, field

KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
PLACEHOLDERS = {"changeme", "your_key_here", "xxx", "todo", "example",
                "placeholder", "insert_here", "your-api-key"}
SECRET_HINTS = ("KEY", "SECRET", "TOKEN", "PASSWORD", "PRIVATE")


@dataclass
class AuditReport:
    variables: dict = field(default_factory=dict)  # key -> masked preview
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors


def mask(value):
    if len(value) <= 4:
        return "****"
    return value[:2] + "*" * (len(value) - 4) + value[-2:]


def parse(text):
    """Return (ordered dict of raw values, list of parse problems)."""
    values, problems = {}, []
    for number, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        if "=" not in line:
            problems.append(f"Line {number}: no '=' in {line[:30]!r}")
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key in values:
            problems.append(f"Line {number}: duplicate key {key}")
        if value[:1] in ("'", '"') and value[-1:] == value[:1] \
                and len(value) >= 2:
            value = value[1:-1]
        elif " " in value and " #" not in value:
            problems.append(f"Line {number}: {key} has unquoted spaces")
        values[key] = value
    return values, problems


def audit(text, required=(), example_keys=()):
    report = AuditReport()
    values, problems = parse(text)
    report.errors.extend(problems)
    for key, value in values.items():
        report.variables[key] = mask(value) if value else "(empty)"
        if not KEY_RE.match(key):
            report.warnings.append(
                f"{key}: use UPPER_SNAKE_CASE for env names")
        if not value:
            report.warnings.append(f"{key}: empty value")
        if value.lower() in PLACEHOLDERS:
            report.errors.append(f"{key}: still a placeholder value")
        if any(hint in key for hint in SECRET_HINTS) \
                and len(value) >= 20 and value.lower() not in PLACEHOLDERS:
            report.warnings.append(
                f"{key}: looks like a real secret - keep this file out "
                "of git and rotate if it was ever committed")
        if value.lower() in ("true", "false", "yes", "no"):
            pass  # fine, but note inconsistent styles are common
    for key in required:
        if key not in values:
            report.errors.append(f"Missing required variable: {key}")
    for key in example_keys:
        if key not in values:
            report.warnings.append(
                f"{key}: present in .env.example but missing here")
    for key in values:
        if example_keys and key not in example_keys:
            report.warnings.append(
                f"{key}: not documented in .env.example")
    return report


def format_report(report):
    lines = ["Env file audit (values masked)"]
    lines += [f"  {key}={preview}"
              for key, preview in report.variables.items()]
    lines += [f"  ERROR: {e}" for e in report.errors]
    lines += [f"  warn:  {w}" for w in report.warnings]
    lines.append("Result: " + ("OK" if report.ok else "problems found"))
    return "\n".join(lines)


SAMPLE = """
# App config
APP_NAME=ShinCraft
debug=true
DATABASE_URL=postgres://localhost:5432/app
API_KEY=sk-live-1234567890abcdef1234567890
STRIPE_SECRET=changeme
APP_NAME=Duplicate
BROKEN LINE WITHOUT EQUALS
EMPTY_VALUE=
"""

if __name__ == "__main__":
    print(format_report(audit(
        SAMPLE, required=["APP_NAME", "DATABASE_URL", "REDIS_URL"],
        example_keys=["APP_NAME", "DATABASE_URL", "API_KEY", "REDIS_URL"])))
