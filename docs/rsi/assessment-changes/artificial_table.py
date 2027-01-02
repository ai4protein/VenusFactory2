"""Small arithmetic example for the statistics tests, without any archive or client."""
from functools import lru_cache

import editions as e
import fictional as fake
import terminal_paths
import monthly


@lru_cache(maxsize=1)
def archive():
    days,roles,_,episodes = fake.new_cases()
    rules = terminal_paths.histories(fake.rules())
    sample = [terminal_paths.project(i,episodes[i],rules) for i in range(4)]
    # Reuse four constructed trials for checking arithmetic only.
    n = len(episodes)
    rows = [dict(sample[i%4],index=i) for i in range(n)]
    months,excluded,info = fake.observed.dependency(days,roles,episodes)
    labels = [int((i+i//11)%7 < 3) for i in range(n)]
    cells = monthly.aggregate(rows,labels,months,excluded)
    sizes = monthly.validate(cells,info)
    saved = monthly.export(cells)
    e.need(monthly.parse(saved) == cells)
    return sample,labels,months,excluded,sizes,saved
