"""Build the public Digital Asset Links document for a Fencecraft Android wrapper."""

import argparse
import json
import re

PACKAGE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+")
FINGERPRINT = re.compile(r"(?:[0-9A-F]{2}:){31}[0-9A-F]{2}")


def asset_links(package: str, fingerprints: list[str]) -> list[dict]:
    if not PACKAGE.fullmatch(package):
        raise ValueError("use an Android application ID, such as com.example.fencecraft")
    normalized = list(dict.fromkeys(item.upper() for item in fingerprints))
    if not normalized or any(not FINGERPRINT.fullmatch(item) for item in normalized):
        raise ValueError("provide each SHA-256 certificate fingerprint as 32 colon-separated hexadecimal bytes")
    return [{
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {"namespace": "android_app", "package_name": package,
                   "sha256_cert_fingerprints": normalized},
    }]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", help="the Android release application ID")
    parser.add_argument("fingerprints", nargs="+", help="SHA-256 public certificate fingerprints")
    args = parser.parse_args()
    try:
        document = asset_links(args.package, args.fingerprints)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(document, indent=2))


if __name__ == "__main__":
    main()
