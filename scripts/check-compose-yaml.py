#!/usr/bin/env python3
"""Parse Compose files, including the !override and !reset tags.

check-yaml uses PyYAML, which has no constructors for those Compose tags.
This hook loads every docker-compose file with those tags accepted, so the
files stay checked after check-yaml skips the ones that use them.
"""

import sys
from pathlib import Path

import yaml


class ComposeLoader(yaml.SafeLoader):
    """Safe loader that accepts Compose merge tags."""


def _construct_compose_tag(loader: ComposeLoader, node: yaml.Node):
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node)
    message = f"unsupported node for a Compose tag: {node.id}"
    raise yaml.constructor.ConstructorError(None, None, message, node.start_mark)


for _tag in ("!override", "!reset"):
    ComposeLoader.add_constructor(_tag, _construct_compose_tag)


def main(argv: list[str]) -> int:
    paths = argv[1:]
    if not paths:
        paths = sorted(str(path) for path in Path().glob("docker-compose*.y*ml"))
    failed = False
    for name in paths:
        try:
            text = Path(name).read_text(encoding="utf-8")
            yaml.load(text, Loader=ComposeLoader)
        except Exception as exc:
            print(f"{name}: {exc}", file=sys.stderr)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
