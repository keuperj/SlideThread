def share(first, *others):
    total = first + sum(others)
    return first / total if total else 0
