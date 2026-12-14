"""Run SupportPilot on local CSV files."""
import argparse
import json
from datetime import datetime, timezone

if __package__:
    from .pilot import analyze, read, instant, export
else:
    from pilot import analyze, read, instant, export


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Check options, CSV fields, dates, dependencies and output directory.\n")


def main():
    parser = PrivateParser(description=__doc__)
    parser.add_argument("tickets")
    parser.add_argument("--history")
    parser.add_argument("--knowledge")
    parser.add_argument("--model-dir")
    parser.add_argument("--threshold", type=float)
    parser.add_argument("--as-of", type=instant, default=datetime.now(timezone.utc))
    parser.add_argument("--graph", action="store_true")
    parser.add_argument("--reports", help="New output directory")
    parser.add_argument("--pdf", action="store_true")
    parser.add_argument("--advisor", choices=["local", "cloud"])
    args = parser.parse_args()
    try:
        tickets = read(args.tickets, {"id", "text"})
        if not tickets:
            raise ValueError("Empty queue")
        history = read(args.history, {"id", "text", "solution"}) if args.history else []
        kb = read(args.knowledge, {"id", "text", "team", "action"}) if args.knowledge else []
        rows = list(analyze(tickets, history, args.as_of, args.model_dir, args.threshold,
                            graph=args.graph, advisor=args.advisor, knowledge=kb))
        if args.pdf and not args.reports:
            parser.error("PDF needs a reports directory")
        if args.reports:
            export(rows, args.reports, args.pdf)
        print(json.dumps({"tickets": rows}, indent=2))
    except Exception:
        parser.error("Analysis failed. Check CSV fields, dates, dependencies and output directory.")


if __name__ == "__main__":
    main()
