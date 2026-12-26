def compare(stability):
    tests = len(stability["scenarios"])
    return dict(
        scenarios=tests,
        always=[r["name"] for r in stability["rows"] if r["top_hits"] == tests],
        variable=[r["name"] for r in stability["rows"] if 0 < r["top_hits"] < tests],
    )
