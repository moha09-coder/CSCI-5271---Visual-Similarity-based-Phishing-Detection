import os

import pandas

INPUTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inputs")

MODELS = ["Phishpedia", "PhishIntention", "Involution", "PhishZoo", "VisualPhishNet", "EMD"]

DATASET_LABEL = {
    "phishing4190": 1,
    "perturbated_dataset": 1,
    "visible_dataset2": 1,
    "archive100": 0,
    "crawl_benign": 0,
}


def load_table(dataset):
    path = os.path.join(INPUTS, f"per_page_{dataset}.csv")
    table = pandas.read_csv(path)
    table["label"] = DATASET_LABEL[dataset]
    return table


def load_applicability():
    path = os.path.join(INPUTS, "applicability.csv")
    return pandas.read_csv(path)
