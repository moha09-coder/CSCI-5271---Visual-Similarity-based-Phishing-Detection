import pandas


def count_votes(table, subset):
    yes = pandas.Series(0, index=table.index)
    n = pandas.Series(0, index=table.index)
    for model in subset:
        can_answer = table[f"{model}:can_answer"]
        flagged = table[f"{model}:flag_dc"]
        yes += (can_answer & flagged).astype(int)
        n += can_answer.astype(int)
    return yes, n


def majority(table, subset, tie):
    yes, n = count_votes(table, subset)
    no = n - yes
    if tie == "phishing":
        decision = yes >= no
    elif tie == "benign":
        decision = yes > no
    else:
        raise ValueError(f"tie must be 'phishing' or 'benign', not {tie!r}")
    decision = decision & (n > 0)
    return decision, n


def k_of_n(table, subset, k):
    yes, n = count_votes(table, subset)
    decision = yes >= k
    return decision, n
