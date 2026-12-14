"""Start one local SupportPilot instance. Run from a private terminal."""
import argparse
import os
from pathlib import Path
import secrets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="Keep case projections under private/")
    parser.add_argument("--knowledge", type=Path, help="Approved knowledge CSV")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        import uvicorn
    except ImportError:
        parser.error("Install requirements-web.txt first")
    if args.save:
        folder = Path(__file__).resolve().parent / "private"
        folder.mkdir(exist_ok=True, mode=0o700)
        os.environ["PILOT_DB"] = str(folder / "cases.sqlite")
    else:
        os.environ.pop("PILOT_DB", None)
    if args.knowledge:
        if not args.knowledge.is_file():
            parser.error("Knowledge CSV unavailable")
        os.environ["PILOT_KB"] = str(args.knowledge.resolve())
    else:
        os.environ.pop("PILOT_KB", None)
    os.environ["PILOT_TOKEN"] = secrets.token_urlsafe(32)
    print(f"Open http://127.0.0.1:{args.port}/")
    print("Keep this temporary access token private:", os.environ["PILOT_TOKEN"])
    uvicorn.run("api.main:app", host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
