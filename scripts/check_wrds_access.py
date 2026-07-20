"""Metadata-only WRDS probe for listed-real-estate calibration inputs."""
from __future__ import annotations

import argparse
import json


CANDIDATES = {
    "crsp": ["dsf", "dsenames"],
    "crsp_a_stock": ["dsf", "dsenames"],
    "comp": ["funda", "company"],
    "comp_na_daily_all": ["funda", "company"],
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    result = {
        "connection_attempted": False,
        "candidate_tables": CANDIDATES,
        "warning": "WRDS equity data does not replace property NOI or loan tapes",
    }
    if args.live:
        try:
            import wrds
        except ImportError as exc:
            raise SystemExit("Install requirements-live.txt before using WRDS") from exc
        db = wrds.Connection(verbose=False)
        try:
            libraries = set(db.list_libraries())
            availability = {}
            for library, required in CANDIDATES.items():
                tables = set(db.list_tables(library=library)) if library in libraries else set()
                availability[library] = {
                    "library_available": library in libraries,
                    "required_tables": {table: table in tables for table in required},
                }
            result.update({"connection_attempted": True, "connection_succeeded": True, "availability": availability})
        finally:
            db.close()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
