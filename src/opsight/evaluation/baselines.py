"""Baselines that establish what a model must beat.

A four-option multiple-choice benchmark has a 25% floor. Without stating it, a 30% result
looks like weak reasoning when it is barely above chance, and a 25% result looks like a
failure when it is exactly chance.

Two baselines are computed here:

**Random choice** — the expected accuracy of picking uniformly at random, which is 1/4 for
four options. Reported with its Wilson interval so it is comparable to a model's figure.

**Position bias** — the distribution of the correct answer across option positions. If the
correct answer sits at position A far more often than at D, a model that always answers A
scores above chance without reading the image. The generator shuffles options with a seeded
stream, so the distribution should be near-uniform; this measures whether it actually is.

A third baseline, **most-common-option**, is the accuracy of always answering the option
value that appears most often as the correct answer across the dataset. It catches a
different shortcut: a model that learns the marginal answer distribution.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from ..evaluation.metrics import Rate, rate
from ..schemas import TaskPackage


@dataclass(frozen=True)
class Baseline:
    """One baseline, with the sample it was computed over."""

    name: str
    description: str
    accuracy: Rate

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "accuracy": self.accuracy.as_dict(),
        }


def random_choice_baseline(packages: list[TaskPackage]) -> Baseline:
    """The expected accuracy of uniform random choice.

    For four options the expectation is exactly 1/4, but the option count is read from the
    tasks rather than assumed, so a dataset with a different arity reports the right floor.

    The expectation is reported as an exact proportion rather than as a rounded count: with
    30 tasks and four options the expected successes are 7.5, and rounding that to 8 would
    report 26.7% instead of 25%.
    """
    if not packages:
        return Baseline("random_choice", "uniform random choice", rate(0, 0))
    option_counts = Counter(len(p.task.options) for p in packages)
    arity = option_counts.most_common(1)[0][0]
    n = len(packages)
    # rate() takes integer successes, so scale to a denominator that divides evenly.
    successes = n
    denominator = n * arity
    return Baseline(
        name="random_choice",
        description=f"uniform random choice over {arity} options",
        accuracy=rate(successes, denominator),
    )


def position_distribution(packages: list[TaskPackage]) -> dict:
    """How often the correct answer sits at each option position.

    A near-uniform distribution means option order carries no signal. A skewed one means a
    model could score above chance by always answering a fixed position.
    """
    if not packages:
        return {
            "counts": {},
            "shares": {},
            "total": 0,
            "expected_share": None,
            "chi2": 0.0,
            "degrees_of_freedom": 0,
            "uniform": False,
        }

    positions: Counter[str] = Counter()
    for package in packages:
        options = package.task.options
        answer = package.ground_truth.correct_answer
        if answer in options:
            index = options.index(answer)
            positions[chr(ord("A") + index)] += 1

    total = sum(positions.values())
    # The position labels are derived from the widest option list, not assumed to be four.
    widest = max(len(p.task.options) for p in packages)
    labels = [chr(ord("A") + index) for index in range(widest)]
    counts = {key: positions.get(key, 0) for key in labels}
    shares = {key: (count / total if total else None) for key, count in counts.items()}
    expected = 1 / len(counts) if counts else None
    # A chi-square goodness-of-fit against uniform, so "near-uniform" is a measurement.
    chi2 = 0.0
    if total and expected:
        for count in counts.values():
            chi2 += (count - total * expected) ** 2 / (total * expected)

    return {
        "counts": counts,
        "shares": shares,
        "total": total,
        "expected_share": expected,
        "chi2": round(chi2, 3),
        "degrees_of_freedom": max(len(counts) - 1, 0),
        "uniform": bool(
            expected is not None
            and all(abs(s - expected) < 0.05 for s in shares.values() if s is not None)
        ),
    }


def most_common_option_baseline(packages: list[TaskPackage]) -> Baseline:
    """The accuracy of always answering the most frequent correct option value.

    This catches a model that learns the marginal answer distribution rather than reading
    the image. On a dataset where one identifier is the answer unusually often, this
    baseline is well above chance.
    """
    if not packages:
        return Baseline("most_common_option", "always answer the most frequent answer", rate(0, 0))
    answers = Counter(p.ground_truth.correct_answer for p in packages)
    most_common, count = answers.most_common(1)[0]
    return Baseline(
        name="most_common_option",
        description=f"always answer {most_common!r}, the most frequent correct answer",
        accuracy=rate(count, len(packages)),
    )


def all_baselines(packages: list[TaskPackage]) -> dict:
    """Every baseline, plus the position distribution."""
    return {
        "random_choice": random_choice_baseline(packages).as_dict(),
        "most_common_option": most_common_option_baseline(packages).as_dict(),
        "position_distribution": position_distribution(packages),
    }
