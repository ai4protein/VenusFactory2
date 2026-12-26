"""Independent, outcome-blind audit of the seven annual venue censuses."""
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


# Load the pilot's projection checks from the repository, never from the cache.
_source = Path(__file__).resolve().parents[1] / "salience-study" / "independent.py"
_spec = spec_from_file_location("_pilot_input_audit", _source)
_audit = module_from_spec(_spec)
_spec.loader.exec_module(_audit)

YEARS = (2010, 2012, 2013, 2014, 2015, 2017, 2018)


def check(base, previous):
    """Return eligible PMID sets keyed by publication year, before splitting.

    The caller supplies the verified historical sets from enroll.prior().
    Only pilot development and assessment venues are blocked. Earlier parent
    training venues remain eligible for the subsequent allocation.
    """
    ids, names, aliases, forbidden, old_train = previous
    for group, valid in (
        (ids, _audit._pmid),
        (names, lambda item: type(item) is bytes and len(item) == 32),
        (aliases, _audit._digest),
        (forbidden, _audit._digest),
        (old_train, _audit._digest),
    ):
        if not isinstance(group, (set, frozenset)) or not all(map(valid, group)):
            raise ValueError("invalid historical identifier or fingerprint collection")
    if not forbidden.isdisjoint(old_train):
        raise ValueError("overlapping pilot training and reserved venues")

    articles, titles, dois = Counter(), Counter(), Counter()
    pending = {year: [] for year in YEARS}
    for year in YEARS:
        # Reconcile the month unions with the annual search and ordered IDs.
        # Check each manifest -> receipt -> input digest and its exact ID slice.
        for row in _audit._pages(Path(base), year):
            pid = row["id"]
            title, keys = _audit._bibliography(row)
            articles[pid] += 1
            if title:
                titles[title] += 1
            dois.update(keys)

            # Count even the ineligible records above. The year in a projection
            # is completion year, distinct from the census publication year.
            if (row["manual"] and row["complete"] and row["protein"] and title
                    and year <= row["year"] <= year + 2 and len(row["topics"]) >= 2
                    and row["journal"] and row["journal"] not in forbidden):
                pending[year].append((pid, title, keys))

    # No first-occurrence wins, including conflicts on a secondary DOI.
    return {
        year: {pid for pid, title, keys in records
               if articles[pid] == 1 and pid not in ids
               and titles[title] == 1 and title not in names
               and all(dois[key] == 1 and key not in aliases for key in keys)}
        for year, records in pending.items()
    }
