"""First-version metadata and dated observations for later alerts, without target outcomes."""
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from source import SUBJECTS, require
import baselines
import calendar_roles


@dataclass(frozen=True, slots=True)
class Entry:
    field: str
    number: int
    period: int
    key: str
    episode: object


def teaching_ids(data):
    names = [*data["fit"], *data["bank"], *(k for wave in data["waves"] for k, _ in wave)]
    require(len(names) == len(set(names)) and set(names) == set(data["features"]))
    return frozenset(names)


def subjects(data, train, model, limits):
    """Verify all roles before decoding the observation dates."""
    require(set(data) == {"features", "dates", "groups"} and set(data["groups"]) == set(SUBJECTS))
    require(type(train) is frozenset and train and train.isdisjoint(data["features"]))
    meta = calendar_roles.parse(data["features"])
    targets, priors = set(), set()
    agenda = []
    for field in SUBJECTS:
        n = 0
        groups = data["groups"][field]
        summary = limits[field]
        require(60 <= len(groups) == summary["groups"])
        months, sizes = Counter(), Counter()
        stamps = []
        for work, known in groups:
            require(1 <= len(work) <= 4 and len(known) == 4)
            require(len(set(work)) == len(work) and len(set(known)) == 4)
            require(targets.isdisjoint(work) and priors.isdisjoint(known))
            targets.update(work)
            priors.update(known)
            require(targets.isdisjoint(priors))
            require(all(meta[k].field == field for k in (*work, *known)))
            month = meta[work[0]].month
            require(date(2022, 7, 1) <= month <= date(2024, 12, 1))
            require(all(month == meta[k].month for k in work))
            order = [meta[k].stratum for k in work]
            require(order == sorted(order))
            observed = [meta[k].day for k in known]
            require(sorted(set(observed)) == observed and observed[-1]+timedelta(days=180) < month)
            for k in known:
                require(data["dates"][k][0] == [1, field, meta[k].day.isoformat()])
            sizes[str(len(work))] += 1
            months[month.strftime("%Y-%m")] += len(work)
            stamps.append(month)
            period = 12*(month.year-2022)+month.month-7
            require(0 <= period < 30)
            for key in work:
                agenda.append((field, n, period, key, known))
                n += 1
        require(sorted(stamps) == stamps and summary["months"] == dict(months) and len(months) >= 24)
        require(summary["sizes"] == dict(sizes) and summary["observations"] == len(groups)*4)
        require(230 <= n == summary["targets"] <= 480 and all(k <= 16 for k in months.values()))
    require(set(meta) == targets | priors and set(data["dates"]) == priors)
    features = {k: baselines.features(v) for k, v in meta.items()}
    outcomes = {k: calendar_roles.flag(v) for k, v in data["dates"].items()}
    return tuple(Entry(field, i, t, k, baselines.episode(i, k, prior, features, outcomes, model))
                 for field, i, t, k, prior in agenda)
