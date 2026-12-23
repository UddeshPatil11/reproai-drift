import json
import sys

from . import causallab, runner


def main():
    if len(sys.argv) != 1:
        raise SystemExit("This demo accepts no command arguments.")
    result = causallab.investigate(runner.run)
    print(json.dumps({"image": runner.IMAGE, "source_sha256": runner.SOURCE,
                      **result.model_dump(mode="json")}, indent=2))
    return 0 if result.state == "COMPLETE" else 1


if __name__ == "__main__":
    sys.exit(main())
