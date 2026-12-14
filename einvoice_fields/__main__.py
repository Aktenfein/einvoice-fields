"""Print selected fields as one JSON object. Use - to read XML from stdin."""
import argparse
import json
import sys

from . import MAX_BYTES, InvoiceError, extract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="XML file or -")
    args = parser.parse_args()
    try:
        if args.file == "-":
            data = sys.stdin.buffer.read(MAX_BYTES + 1)
        else:
            with open(args.file, "rb") as stream:
                data = stream.read(MAX_BYTES + 1)
        result = extract(data)
    except OSError:
        print("Cannot read input", file=sys.stderr)
        return 2
    except InvoiceError as err:
        print(str(err), file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
