# Contributing

Create a branch from main. Keep changes small enough to review. Use synthetic fixtures only. Include an example of the behavior you changed and its failure mode. Keep raw inputs out of output fields, trace data, logs and exceptions.

Run from the repository root with Python 3.12 in a virtual environment.

    python -m pip install -r requirements-web.txt -r requirements-extra.txt
    python -m unittest discover -s tests -v
    python benchmarks/evaluate.py
    python benchmarks/holdout.py
    python tools/package.py community.zip

Optional model runs take a local model directory as the final argument to each benchmark. Record both the default and optional results when changing routing. Preserve the frozen set. Add new cases separately and identify any tuning examples.

Review the staged diff and filenames, then open a pull request against main. Describe privacy implications and which optional features were tested. Wait for SupportPilot unit tests. See [security guidance](SECURITY.md) before reporting sensitive issues.
