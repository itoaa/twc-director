#!/usr/bin/env python3
"""Check a dumped `esphome config` output for LEDC on GPIO 25/26/27.

--absent  fail if LEDC drives GPIO 25, 26 or 27 (base / veroboard config)
--expect  fail if those three LEDC pins are not all present (rev 0.3 example)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None


def _safe_loader():
    """Loader that treats ESPHome tags (!secret, !lambda, !include, ...) as plain values."""

    class Loader(yaml.SafeLoader):
        pass

    def _unknown(loader, tag_suffix, node):
        if isinstance(node, yaml.ScalarNode):
            return loader.construct_scalar(node)
        if isinstance(node, yaml.SequenceNode):
            return loader.construct_sequence(node)
        if isinstance(node, yaml.MappingNode):
            return loader.construct_mapping(node)
        return None

    Loader.add_multi_constructor("!", _unknown)
    return Loader

LED_PINS = {25, 26, 27}


def _pin_number(pin) -> int | None:
    if pin is None:
        return None
    if isinstance(pin, int):
        return pin
    if isinstance(pin, str):
        m = re.search(r"(\d+)", pin)
        return int(m.group(1)) if m else None
    if isinstance(pin, dict):
        for key in ("number", "pin", "gpio"):
            if key in pin:
                return _pin_number(pin[key])
    return None


def ledc_pins(config: dict) -> set[int]:
    found: set[int] = set()
    outputs = config.get("output") or []
    if isinstance(outputs, dict):
        outputs = list(outputs.values())
    for item in outputs:
        if not isinstance(item, dict):
            continue
        platform = str(item.get("platform", "")).lower()
        if platform != "ledc":
            continue
        num = _pin_number(item.get("pin"))
        if num is not None:
            found.add(num)
    return found


def load_config(path: Path) -> dict:
    text = path.read_text()
    if yaml is None:
        raise SystemExit("PyYAML is required to parse esphome config output")
    data = yaml.load(text, Loader=_safe_loader())
    if not isinstance(data, dict):
        raise SystemExit(f"{path}: expected a YAML mapping, got {type(data).__name__}")
    return data


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("config_dump")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--absent", action="store_true", help="base config: no LEDC on 25/26/27")
    group.add_argument("--expect", action="store_true", help="rev 0.3 config: LEDC on 25/26/27")
    args = parser.parse_args()

    path = Path(args.config_dump)
    pins = ledc_pins(load_config(path))
    led_used = pins & LED_PINS
    print(f"LEDC pins in {path}: {sorted(pins) or '(none)'}")

    if args.absent:
        if led_used:
            print(f"ERROR: base config must not use LEDC on GPIO 25/26/27, found {sorted(led_used)}", file=sys.stderr)
            return 1
        if "ledc" in path.read_text().lower() and not pins:
            # LEDC present on other pins is fine; only 25/26/27 are forbidden.
            pass
        print("OK: no LEDC on GPIO 25/26/27")
        return 0

    missing = LED_PINS - pins
    if missing:
        print(f"ERROR: rev 0.3 config missing LEDC on GPIO {sorted(missing)}", file=sys.stderr)
        return 1
    print("OK: LEDC present on GPIO 25, 26 and 27")
    return 0


if __name__ == "__main__":
    sys.exit(main())
