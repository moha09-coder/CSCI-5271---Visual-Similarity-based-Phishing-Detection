from itertools import combinations

from load import load_applicability


def answers_type():
    summary = load_applicability()
    pages_answered = summary.groupby(["input_type", "model"])["can_answer"].sum()

    can = {}
    for input_type in sorted(summary["input_type"].unique()):
        can[input_type] = set()
    for (input_type, model), count in pages_answered.items():
        if count > 0:
            can[input_type].add(model)
    return can


def all_subsets(models):
    subsets = []
    for size in range(1, len(models) + 1):
        subsets.extend(combinations(models, size))
    return subsets


def covers_every_type(subset, can):
    for input_type in can:
        found = False
        for model in subset:
            if model in can[input_type]:
                found = True
        if not found:
            return False
    return True


def covering_subsets(models):
    can = answers_type()
    valid = []
    for subset in all_subsets(models):
        if covers_every_type(subset, can):
            valid.append(subset)
    return valid
