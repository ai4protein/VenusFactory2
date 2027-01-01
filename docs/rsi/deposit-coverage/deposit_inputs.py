"""Return numerical observations for the assigned articles. Keep final flags in a separate release."""
from urllib.parse import urlsplit
import re

from deposit_service import need, order, pack
import deposit_collect as intake
import deposit_records as fields
from deposit_history import text_fields
import verify_deposit_records as peer
import access_forecast as forecast
import access_inputs as common
import access_opportunities as fitting
import verify_forecasts as independent


def target(row):
    links = row.get("link", [])
    need(type(links) is list)
    found = False
    for item in links:
        need(type(item) is dict)
        url = fields.field(item, "URL")
        if item.get("intended-application") != "text-mining" or not url:
            continue
        try:
            parsed = urlsplit(url)
            ok = bool(parsed.scheme in ("https", "http") and parsed.hostname
                      and not any(c.isspace() for c in parsed.hostname))
        except ValueError:
            ok = False
        found |= ok
    # Check the decision independently from the parsed fields. Only the
    # deposited string is read. No address is fetched or followed.
    other = any(re.match(r"^https?://(?:[^/?#]*@)?(?:\[[a-f0-9:.]+\]|[^@/?#:\s\[\]]+)(?=[:/?#]|$)",
                         (entry.get("URL") or "").strip(), re.IGNORECASE | re.ASCII)
                for entry in links if entry.get("intended-application") == "text-mining")
    need(found == other, "link readers disagree")
    return int(found)


def features(item):
    full, _ = fields.contributor_strings(item)
    title = fields.strings(item, "title")[0]
    calendar = item["published"]["date-parts"][0]
    need(len(calendar) == 3 and calendar[0] == 2026)
    name = text_fields.clean(title)
    terms = fields.words(name)
    byline = sum(bool(fields.words(v)) for v in full.split(","))
    letters = sum(len(w) for w in terms)
    digits = sum(any(ch.isdigit() for ch in x) for x in terms)
    count = len(terms)
    need(count and byline)
    scaled = forecast.p.scaled
    x = (scaled(count-14, 14), scaled(byline-8, 8), scaled(letters-6*count, 4*count),
         scaled(4*digits, count), 1000*int(":" in name or "?" in name), 1000*int(not name.isascii()),
         scaled(calendar[0]-2024, 1), 1000*int(not full.isascii()))
    values = forecast.Features(x, sum(byline > t for t in (1, 4, 8)))
    actual = dict(title=item["title"][0], authorString=", ".join(peer.names(item)[0]),
                  firstPublicationDate=str(calendar[0]))
    independent.attributes(actual, text_fields.clean, values)
    need(values.values[6] == 1000)
    return [*values.values, values.band]


def slots(assignment):
    need(set(assignment) == set(fields.MINIMUM))
    result, journals = {}, set()
    for role, panels in assignment.items():
        need(role in fields.MINIMUM and len(panels) >= fields.MINIMUM[role])
        for i, panel in enumerate(panels):
            need(panel["group"] not in journals and not panel["own"] and len(panel["works"]) == 8)
            journals.add(panel["group"])
            for j, key in enumerate(panel["works"]):
                need(re.fullmatch("[a-f0-9]{64}", key) and key not in result)
                result[key] = (role, i, j)
    need(len(journals)*8 == len(result))
    return result


def extract(assignment, report, *, phase, stream=intake.replay):
    need(phase in ("fit", "support", "terminal"))
    role = "fit" if phase == "fit" else "assessment"
    future = phase == "terminal"
    positions = {k: (i, j) for k, (kind, i, j) in slots(assignment).items()
                 if kind == role and (not future or j >= 4)}
    observed = {}
    for _, row in stream(report):
        identity = order("work", row["DOI"].strip().casefold())
        if identity not in positions:
            continue
        i, j = positions[identity]
        need((i, j) not in observed)
        if future:
            observed[i, j] = target(row)
        else:
            label = target(row) if phase == "fit" or j < 4 else None
            observed[i, j] = [features(row), label]
    need(set(observed) == set(positions.values()))
    result = []
    for i, panel in enumerate(assignment[role]):
        if future:
            result.append([observed[i, k] for k in range(4, 8)])
        elif phase == "fit":
            result.append([observed[i, k] for k in range(8)])
        else:
            values, known = zip(*(observed[i, k] for k in range(8)), strict=True)
            need(known[4:] == (None,)*4)
            result.append(dict(x=list(values), known=list(known[:4]), own=False, previous=panel["previous"]))
    return result


def ready(panels, report):
    for records in panels:
        for vector, _ in records:
            need(common.features(vector).values[6] == 1000)
    samples = tuple(map(fitting.decode, panels))
    need(len(samples) == report["sizes"]["fit"] >= 32)
    labels = [y for _, flags in samples for y in flags]
    summary = [labels.count(v) for v in (0, 1)]
    need(sum(summary) == len(labels) == 8*len(samples))
    return samples, summary, min(summary) >= 32


def reference(samples):
    values = forecast.fit(samples)
    independent.verify_fit(samples, values)
    return values


def members(placement):
    aliases = {}
    return [aliases.setdefault(panel["member"], len(aliases)) for panel in placement["assessment"]]


def verify(data, report):
    need(set(data) == {"fit", "support", "members", "contact", "reference"})
    train, _, adequate = ready(data["fit"], report)
    need(adequate)
    fit = reference(train)
    need(pack(fit.describe()) == pack(data["reference"]))
    n = report["sizes"]["assessment"]
    need(len(data["support"]) == len(data["members"]) == len(data["contact"]) == n >= 64)
    counts, match, med, neither = {}, 0, 0, 0
    for panel, index, contact in zip(data["support"], data["members"], data["contact"], strict=True):
        points, _ = common.panel(panel)
        need(all(point.values[6] == 1000 for point in points))
        need(not panel["own"] and type(contact) is bool and type(index) is int)
        need(index in counts or index == len(counts))
        counts[index] = counts.get(index, 0)+1
        match += panel["previous"]
        med += contact
        neither += not (panel["previous"] or contact)
    need(len(counts) == report["distinct_members"] and max(counts.values()) == report["largest"])
    need((med, match, neither) == (report["med_overlap"], report["fit_overlap"], report["neither"]))
    return fit
