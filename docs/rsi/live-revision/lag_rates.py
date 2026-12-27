"""Frozen-window probability estimators for one publication panel."""

from fractions import Fraction as Q


_PPM = 1_000_000


def _check_key(venue, weekday):
    if type(venue) is not str or not venue.strip():
        raise ValueError("Expected a nonempty venue key")
    if type(weekday) is not int or not 0 <= weekday <= 6:
        raise ValueError("Weekday must be an integer from 0 through 6")


def _shrink(counts, prior, strength):
    n, k = counts
    return (k + strength * prior) / (n + strength) if n else prior


def _eb_strength(journals, q):
    """Ordered distinct pairs, weighted by pair count across journals."""
    pairs = both = first = 0
    for n, k in journals.values():
        pairs += n * (n - 1)
        both += k * (k - 1)
        first += k * (n - 1)
    # Sum (y_i-q)(y_j-q) over pairs using three integer moments.
    covariance = both - 2*q*first + q*q*pairs
    if not pairs or covariance <= 0:
        return None
    correlation = min(Q(1), covariance / (pairs*q*(1-q)))
    return 1/correlation - 1


class Rates:
    """One instance per panel. Only observe advances the prediction clock."""

    def __init__(self):
        self._journals = {}
        self._weekdays = {}
        self._recent = ()
        self._count = self._late = 0
        self._loss = [0] * 5
        self._q = None

    def predict(self, venue, weekday):
        """Return q, journal, weekday, recent, combined, selector and EB in ppm."""
        _check_key(venue, weekday)
        if self._q is None:
            raise ValueError("Observe the initialization batch before predicting")
        q = self._q
        journal = self._journals.get(venue, (0, 0))
        day = _shrink(self._weekdays.get(weekday, (0, 0)), q, 8)
        values = (q, _shrink(journal, q, 4), day, self._recent_rate,
                  _shrink(journal, day, 4))
        eb = q if self._strength is None else _shrink(journal, q, self._strength)
        # Round only the final rates. Fraction rounds exact half ties to even.
        ppm = tuple(round(value * _PPM) for value in values)
        return (*ppm, ppm[self._winner], round(eb * _PPM))

    def observe(self, batch):
        """Score the whole completed batch before adding any of its labels."""
        if type(batch) is not tuple or not batch:
            raise ValueError("Expected a nonempty tuple of observations")
        cells = {}
        for row in batch:
            if type(row) is not tuple or len(row) != 3:
                raise ValueError("Expected (venue, weekday, outcome)")
            venue, weekday, y = row
            _check_key(venue, weekday)
            if type(y) is not int or y not in (0, 1):
                raise ValueError("Outcome must be the integer 0 or 1")
            n, k = cells.get((venue, weekday), (0, 0))
            cells[venue, weekday] = n + 1, k + y

        if self._q is not None:
            for key, (n, k) in cells.items():
                for i, ppm in enumerate(self.predict(*key)[:5]):
                    self._loss[i] += (n-k)*ppm**2 + k*(_PPM-ppm)**2
        self._winner = min(range(5), key=self._loss.__getitem__)

        total = 0
        for (venue, weekday), (n, k) in cells.items():
            total += k
            for counts, key in ((self._journals, venue), (self._weekdays, weekday)):
                old_n, old_k = counts.get(key, (0, 0))
                counts[key] = old_n + n, old_k + k
        self._count += len(batch)
        self._late += total
        self._q = Q(2*self._late + 1, 2*(self._count + 1))
        self._recent = self._recent[-1:] + ((len(batch), total),)
        recent = (sum(n for n, _ in self._recent), sum(k for _, k in self._recent))
        self._recent_rate = _shrink(recent, self._q, 4)
        self._strength = _eb_strength(self._journals, self._q)
