"""Two tiny illustrative checks for P01 using only built-in Python."""
def check(actual, expected):
    if actual != expected:
        raise AssertionError(f"Expected {expected!r}, received {actual!r}")
    print(f"PASS  {actual!r}")


def iou(a, b):
    return len(a & b) / len(a | b) if a | b else None
check(iou({1,2,3},{2,3,4}), 0.5)
check(iou(set(),set()), None)
