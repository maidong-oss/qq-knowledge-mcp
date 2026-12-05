"""Validate manifests against the published Agent Plugins 1.0.0 schemas."""

import argparse
import json
from pathlib import Path
from urllib.request import urlopen

from jsonschema import Draft202012Validator


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--schema-dir", type=Path, help="Use a previously downloaded schema directory"
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1] / "plugins" / "qq-knowledge"
    for name in ("plugin", "mcp"):
        filename = name + ".schema.json"
        if args.schema_dir:
            schema = json.loads((args.schema_dir / filename).read_text(encoding="utf-8"))
        else:
            # Fixed public HTTPS schema authority, no user-controlled URL.
            with urlopen(
                "https://agent-plugins.org/schemas/1.0.0/" + filename, timeout=30
            ) as stream:  # noqa: S310
                schema = json.load(stream)
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(
            json.loads((root / (name + ".json")).read_text(encoding="utf-8"))
        )
        print(name + ": Agent Plugins 1.0.0 schema passed")


if __name__ == "__main__":
    main()
