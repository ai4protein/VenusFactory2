# Availability of versioned PMC articles in new journals

## The closed Europe PMC series

All [24 review requests](format.json) were unobserved. Their [72 attempts](format.jsonl) returned HTTP 500. No article was parsed and no query could be assessed. These observations cannot distinguish service state, a request compatibility issue or an article-specific problem. The series is closed. Its journal components and article identifiers remain excluded. No attempt will be made to retrieve any of those 24 articles from another service.

## A separate edition study

Evaluate the feasibility of using **version 1** of the [NLM PMC Article Datasets](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/). Use the documented [public XML object layout](https://pmc-oa-opendata.s3.amazonaws.com/README.txt) for this new study. A version need not be the most recent version. This scope permits a single documented edition, with no version search, credentials, article substitution or combination with the first series. The journal set and edition differ, so the two studies cannot estimate the causal effect of changing the source.

Reserve eight additional singleton journal components in each of the two [strata](SCOPE.md) by fresh, deterministic SHA-256 ordering. Use no component from the preceding pilot. Freeze the assignment, software and independent source before the first request. Keep all 16 of these components out of any future evaluation whatever the outcome.

## Requests and reporting

Allow at most three attempts on the prespecified transient errors with a minimum one-second spacing, one connection and the same size limit. Reject redirects. Stop on an access denial, rate limit, unexpected failure or three consecutive articles that exhaust transient retries. Log individual missing version 1 objects and oversize inputs as unobserved. Record every attempt and do not retry a completed position. A halted series requires review.

Apply the unchanged [CC BY 4.0, bibliographic and narrative checks](FORMAT.md). Keep the same structure-only measurements. Store source locators and exclusion signatures privately. Do not save XML or retain publication or paragraph text from this exercise. No ranking rule or scientific task outcome participates. Before further use inspect retrieval yield, the number of eligible reviews per stratum and how many disjoint contexts they can support. Report deficiencies before defining any new evaluation.

Verify the assignment with `edition.py --verify-plan PIN` and the structural summaries with `edition.py --verify PIN`, using the SHA-256 of [edition.lock](edition.lock).
