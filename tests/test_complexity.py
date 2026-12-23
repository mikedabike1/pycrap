from pycrap.complexity import analyze_source_complexity


def _by_qualname(source: str):
    return {m.qualname: m for m in analyze_source_complexity(source, "sample.py")}


def test_simple_and_branching_functions():
    src = """
def trivial(x):
    return x + 1

def branching(a, b, c):
    if a and b:
        return 1
    elif c:
        for i in range(3):
            if i == 2:
                return i
    return 0
"""
    metrics = _by_qualname(src)
    assert metrics["trivial"].complexity == 1
    assert metrics["trivial"].kind == "function"
    # 1 base + if(1) + and(1) + elif(1) + for(1) + if(1) = 6
    assert metrics["branching"].complexity == 6


def test_nested_functions_and_classes_are_isolated():
    src = """
class Service:
    def outer(self, items):
        def inner(x):
            return x if x > 0 else 0
        return [inner(i) for i in items if i is not None]

    async def fetch(self, ok):
        try:
            return ok or False
        except Exception:
            return False
"""
    metrics = _by_qualname(src)
    assert set(metrics) == {
        "Service.outer",
        "Service.outer.inner",
        "Service.fetch",
    }
    assert metrics["Service.outer"].kind == "method"
    # 1 base + comprehension loop(1) + comprehension if(1) = 3
    assert metrics["Service.outer"].complexity == 3
    assert metrics["Service.outer.inner"].kind == "function"
    # 1 base + IfExp(1) = 2
    assert metrics["Service.outer.inner"].complexity == 2
    assert metrics["Service.fetch"].kind == "async_method"
    # 1 base + or(1) + except(1) = 3
    assert metrics["Service.fetch"].complexity == 3


def test_match_statement_complexity():
    src = """
def handle(cmd):
    match cmd:
        case "a":
            return 1
        case x if x > 0:
            return 2
        case _:
            return 0
"""
    metrics = _by_qualname(src)
    # 1 base + "a"(1) + x(1) + guard(1) + wildcard(0) = 4
    assert metrics["handle"].complexity == 4
