def score(decision, label, n_answering):
    label = label.astype(bool)
    pages = len(decision)

    tp = int((decision & label).sum())
    fn = int((~decision & label).sum())
    fp = int((decision & ~label).sum())
    tn = int((~decision & ~label).sum())

    if label.all():
        rate = tp / pages
    else:
        rate = fp / pages

    not_covered = int((n_answering == 0).sum())
    coverage = 1 - not_covered / pages

    return {"pages": pages, "tp": tp, "fn": fn, "fp": fp, "tn": tn,
            "rate": rate, "coverage": coverage, "not_covered": not_covered}


def score_by_type(table, decision, n_answering):
    scores = {}
    scores["all"] = score(decision, table["label"], n_answering)
    for input_type in sorted(table["input_type"].unique()):
        rows = table["input_type"] == input_type
        scores[input_type] = score(decision[rows], table["label"][rows], n_answering[rows])
    return scores
