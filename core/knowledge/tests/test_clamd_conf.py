from pathlib import Path

from fource.common import Settings

CONF = Path(__file__).parents[3] / "deploy" / "config" / "clamav" / "clamd.conf"


def test_clamd_conf_agrees_with_the_settings() -> None:
    lines = CONF.read_text(encoding="utf-8").splitlines()
    options = dict(line.split(maxsplit=1) for line in lines if line and not line.startswith("#"))
    fields = Settings.model_fields
    largest = f"{fields['clamav_max_mb'].default}M"
    timeout_rules = fields["clamav_timeout_seconds"].metadata
    [lowest_timeout] = [rule.ge for rule in timeout_rules if hasattr(rule, "ge")]

    assert int(options["TCPSocket"]) == fields["clamav_port"].default
    assert "LocalSocket" not in options
    # A file up to 4CE's cap is scanned whole, and clamd says so when it couldn't be.
    assert options["StreamMaxLength"] == options["MaxFileSize"] == largest
    assert options["AlertExceedsMax"] == "yes"
    # clamd gives up first, so a slow scan is clamd's answer and not 4CE's timeout.
    assert int(options["MaxScanTime"]) < 1000 * lowest_timeout
