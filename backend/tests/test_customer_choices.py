from pipelines.customer_choices import choices


def test_separate_peer_groups_and_exclude_unknown_signals():
    rows = [
        dict(code=str(i), name=f"Phường {i}", area=1, population=1000, office=i, count=1) for i in range(5)
    ]
    r = choices([*rows, dict(rows[1], name="Xã A"), dict(rows[3], count=0)])
    assert not r["groups"]["Xã"]["office"]
    peers = r["groups"]["Phường"]["office"]
    assert len(peers) == 4
    assert peers[-1]["ranks"] == [1, 1, 1] and peers[0]["ranks"] == [4, 4, 4]
    assert peers[-1]["scores"] == [67.5, 77.5, 87.5]
    for row in rows:
        row["office"] = 1
    ties = choices(rows)["groups"]["Phường"]["office"]
    assert all(t["scores"] == [50] * 3 and t["ranks"] == [1] * 3 for t in ties)
