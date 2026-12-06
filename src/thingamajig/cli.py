"""Command-line entry point."""

import argparse

from thingamajig.core import project_info


def main() -> None:
    info = project_info()
    parser = argparse.ArgumentParser(
        prog="thingamajig",
        description="ThingAmaJig research harness scaffold",
    )
    parser.add_argument("--version", action="version", version=f"{info.name} {info.version}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("info", help="Show project information")
    args = parser.parse_args()

    if args.command == "info":
        print(f"{info.name} {info.version}")
        print(info.status)
        print(f"Initial research domains: {', '.join(info.domains)}")


if __name__ == "__main__":
    main()
