"""Score a committed JSONL submission in private evaluator storage."""

import argparse
from pathlib import Path

from opsight.evaluation.protected import score_submission

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--dataset", type=Path, required=True)
parser.add_argument("--submission", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
if __name__ == "__main__":
    args = parser.parse_args()
    result = score_submission(args.dataset, args.submission, args.output)
    print(result["metrics"])
