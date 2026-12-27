from typing import Any

from app.repositories import stats as repo
from app.services.ranking import MAX_COMPARE
from app.services.scoring import DEFAULT_WEIGHTS, LABELS, SHORT_LABELS


def meta() -> dict[str, Any]:
    r = dict(repo.overview_counts())
    r["sources"] = repo.all_sources()
    r["weights"] = DEFAULT_WEIGHTS
    r["weight_labels"] = LABELS
    r["weight_short_labels"] = SHORT_LABELS
    r["unused_weights"] = [] if repo.has_direct_demand() else ["demand"]
    r["max_compare"] = MAX_COMPARE
    return r
