import os

import pandas

from load import MODELS, load_table
from rules import majority, k_of_n
from subsets import answers_type, covering_subsets, covers_every_type
from metrics import score_by_type

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "results")

DATASETS = ["phishing4190", "archive100", "crawl_benign", "perturbated_dataset", "visible_dataset2"]
FAMILIES = ["majority", "k_of_n"]
TIE_RULES = ["phishing", "benign"]


def param_name(family):
    if family == "majority":
        return "tie"
    else:
        return "k"


def file_name(family):
    if family == "majority":
        return "majority_vote"
    else:
        return "k_of_n"


def param_values(family, subset):
    if family == "majority":
        return TIE_RULES
    else:
        return range(1, len(subset) + 1)


def run_rule(table, family, subset, value):
    if family == "majority":
        return majority(table, subset, value)
    else:
        return k_of_n(table, subset, value)


def make_row(rule, kind, models, size, param, value, dataset, table, input_type, scores):
    row = {"rule": rule, "kind": kind, "models": models, "size": size, param: value,
           "dataset": dataset, "label": int(table["label"].iloc[0]), "input_type": input_type}
    for key in scores:
        row[key] = scores[key]
    return row


def run_singles(tables, param):
    rows = []
    for dataset, table in tables.items():
        for model in MODELS:
            decision, n = majority(table, (model,), "phishing")
            scores_by_type = score_by_type(table, decision, n)
            for input_type, scores in scores_by_type.items():
                rows.append(make_row(model, "single", model, 1, param, "", dataset, table, input_type, scores))
    return pandas.DataFrame(rows)


def run_family(tables, family):
    param = param_name(family)

    subsets = []
    for subset in covering_subsets(MODELS):
        if len(subset) > 1:
            subsets.append(subset)

    rows = []
    for dataset, table in tables.items():
        for subset in subsets:
            models = "+".join(subset)
            for value in param_values(family, subset):
                rule = f"{family}[{models}] {param}={value}"
                decision, n = run_rule(table, family, subset, value)
                scores_by_type = score_by_type(table, decision, n)
                for input_type, scores in scores_by_type.items():
                    rows.append(make_row(rule, family, models, len(subset), param, str(value),
                                         dataset, table, input_type, scores))
    return pandas.DataFrame(rows)


def make_table(results, param):
    can = answers_type()
    whole = results[results["input_type"] == "all"]
    keep = []
    for models in whole["models"]:
        keep.append(covers_every_type(models.split("+"), can))
    whole = whole[keep]

    table = whole.pivot_table(index=["models", param], columns="dataset", values="rate", aggfunc="first")
    label = whole.groupby("dataset")["label"].first()

    phishing = []
    benign = []
    for dataset in DATASETS:
        if label[dataset] == 1:
            phishing.append(dataset)
        else:
            benign.append(dataset)

    caught_columns = []
    false_alarm_columns = []
    new_names = {}
    for dataset in phishing:
        new_names[dataset] = f"caught: {dataset}"
        caught_columns.append(f"caught: {dataset}")
    for dataset in benign:
        new_names[dataset] = f"false alarms: {dataset}"
        false_alarm_columns.append(f"false alarms: {dataset}")
    table = table.rename(columns=new_names)

    table["caught (avg)"] = table[caught_columns].mean(axis=1)
    table["false alarms (avg)"] = table[false_alarm_columns].mean(axis=1)

    table = table.reset_index()
    table["models"] = table["models"].str.replace("+", " + ", regex=False)
    table[param] = table[param].replace("", "-")

    columns = ["models", param] + caught_columns + ["caught (avg)"] + false_alarm_columns + ["false alarms (avg)"]
    table = table[columns]
    table = table.sort_values(["false alarms (avg)", "caught (avg)"], ascending=[True, False])
    return table


def main():
    tables = {}
    for dataset in DATASETS:
        tables[dataset] = load_table(dataset)

    for family in FAMILIES:
        param = param_name(family)
        singles = run_singles(tables, param)
        combined = run_family(tables, family)
        results = pandas.concat([singles, combined], ignore_index=True)
        table = make_table(results, param)

        base = os.path.join(OUT_DIR, file_name(family))
        table.to_csv(base + ".csv", index=False)
        results.to_csv(base + "_detail.csv", index=False)
        print(f"{family}: wrote {len(table)} rules to {base}.csv, details in {file_name(family)}_detail.csv")


if __name__ == "__main__":
    main()
