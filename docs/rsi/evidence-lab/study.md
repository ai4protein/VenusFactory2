# Does recording past trials improve literature screening?

## Scope

The study separates three questions. Can an agent design a search procedure that transfers to a different article sample? Does each revision improve on its predecessor? Does exposing the agent to earlier trial results help beyond carrying forward the current procedure? A reduction in prediction error relative to a fixed starting procedure addresses only the first question.

## Study design

We sampled 3,900 distinct Europe PMC records from the MED collection. The first sample comprised 100 records per query and publication year for structural biology, proteomics and bioinformatics from 2017 to 2025. An external sample comprised 100 per query and year for mass spectrometry, cell biology and computational biology from 2022 to 2025. No PMID occurred in both samples. Each query used the first page of results in the default service order. We ordered records within that page by a digest of the identifier, applied exclusions and retained eligible records up to the stratum quota. This design balances query groups within years. Neither the retrieval order nor the queries define a representative sample of biomedical publications.

The outcomes were an indexed publication type of Review and the open-access flag at retrieval. Both were recorded for each article. The latter may change after publication. We used the query group, title length and the presence of a colon or question mark. The journal identifier was used only for estimating uncertainty. Article identifiers, raw titles and abstracts were excluded from model prompts. These tasks measure the predictability of bibliographic metadata. They provide no direct measurement of protein properties or experimental efficacy.

Agent described the initial sample and proposed a question. Scientist supplied a hypothesis, rationale, falsification criterion and machine-readable search procedure at each of three iterations. Researcher received the resulting comparisons and proposed a follow-up question. A deterministic evaluator fitted the estimators, compared predictions and enforced the admission rule. The model could alter the candidate strata, quantile, smoothing, ranking penalty and threshold for a future proposal. The model weights, evaluator and application code were fixed.

### Search and admission

For an evaluation year *t*, we fitted each estimator on years before *t* − 1 and selected an estimator on year *t* − 1. Title length was split at a training sample quantile. A stratum with *k* positive records among *n* observations received probability (*k* + *a p*) / (*n* + *a*), where *p* denotes the training prevalence and *a* the smoothing parameter. Each search compared four candidate partitions with a constant predictor. The founder evaluated each of the four features separately, used the median length and set *a* to 24. New procedures could combine up to three features per partition.

Ranking used the mean reduction in Brier loss relative to the constant, less a multiple of the journal-clustered standard error. The constant remained eligible with score zero. We define gain as the mean reference loss minus the mean candidate loss on the same articles. For article differences *dᵢ*, mean *D*, *N* articles and *J* journal clusters, the standard error was

$$
\frac{1}{N}\sqrt{\frac{J}{J-1}\sum_{j=1}^{J}
\left[\sum_{i\in j}(d_i-D)\right]^2}.
$$

The first comparison and subsequent audit years were 2019 and 2020, 2021 and 2022, and 2023 and 2024. A proposed procedure advanced provisionally if its gain exceeded the parent threshold times its standard error and the numerical floor of 10⁻¹². A subsequent gain above the same floor retained the proposal. Otherwise a provisional change was reversed. A failed first comparison left the parent in place. The audit was computed even for rejected proposals. Each new year used a fresh fit and selection. Audit articles were distinct from the preceding year's articles, although earlier records could subsequently enter calibration or training.

All checkpoints were then compared on the same 300 articles from 2025 in each sample. The external evaluation refitted each stored procedure on 2022–2023 and selected the estimator on 2024. Only the procedure transferred. We specified the [external comparison](EXTERNAL_PLAN.md) after inspecting development decisions. We subsequently designed a [history ablation](HISTORY_PLAN.md) that shared the first proposal, then removed the descriptions and outcomes of previous trials from the next two prompts while retaining each arm's own active procedure. Each arm used one proposal per generation and four candidate evaluations per search. Token counts differed. We analysed one paired path per endpoint. There was no prospective registration or random assignment to model draws.

## Results

Four of the six primary proposals were retained. Both rejections occurred for open access. No provisional update was reversed. The inherited admission multiplier remained zero throughout the primary paths, so a small positive gain could pass despite substantial uncertainty.

| Endpoint | 2025 sample | Founder loss | G1 gain | G2 gain | G3 gain | G3 gain SE |
|---|---|---:|---:|---:|---:|---:|
| Review indexing | Original | 0.184793 | 0.017917 | 0.018028 | 0.017883 | 0.005626 |
| Review indexing | External | 0.185609 | 0.009860 | 0.010366 | 0.010125 | 0.004260 |
| Open access | Original | 0.250508 | 0 | 0.000032 | 0.000032 | 0.000088 |
| Open access | External | 0.247811 | 0 | −0.000030 | −0.000030 | 0.000039 |

The review-indexing search selected the joint query group and title length partition at G1 in both samples. The founder selected title length alone in the first sample and query group alone in the external sample. Most of the observed reduction in error was present at G1. The third revision increased loss relative to the second by 0.000145 (SE 0.000259) and 0.000241 (SE 0.000235), respectively. A separate three-generation run of the same endpoint through the SSH connection also peaked at G2, with respective G3 gains of 0.017727 and 0.009721 over the founder. This run reused the same articles.

For open access, the G2 search retained the founder's selected partition in both samples and increased smoothing from 24 to 48. The very small reduction in loss in the initial sample changed sign in the external sample. Replaying the rejected G3 proposal in isolation yielded the same loss as its parent on the initial sample and increased external loss by 0.000214. This diagnostic does not reconstruct the subsequent behaviour of an agent following a different history.

### Contribution of prior trial descriptions

Positive contrasts favour retaining the previous trial descriptions. The contrast is the loss with those descriptions omitted minus the loss with them supplied.

| Endpoint | Sample | G2 contrast | G3 contrast | G3 SE |
|---|---|---:|---:|---:|
| Review indexing | Original | 0.000026 | −0.000119 | 0.000239 |
| Review indexing | External | 0.000117 | −0.000124 | 0.000116 |
| Open access | Original | 0.000032 | −0.003198 | 0.005886 |
| Open access | External | −0.000030 | 0.000214 | 0.000300 |

The advantage of including prior trial descriptions changed direction across generations or samples. The standard errors describe article variation conditional on these procedures. They exclude variation from generating a new sequence of proposals. The experiment provides no consistent evidence that disclosing prior trials improves revision quality.

### Questions raised by Researcher

Researcher asked whether the third review-indexing strategy improved on the second in any query group. The paired differences favoured G3 in proteomics (+0.000499) and mass spectrometry (+0.000531), one group in each sample. The remaining four differences favoured G2. For open access, Researcher asked about variation in final gains within the original sample. The gains were −0.000133 for bioinformatics, +0.000030 for structural biology and +0.000200 for proteomics. These exploratory comparisons reuse the final evaluation articles.

## Interpretation

The joint query group and title length partition merits follow-up for review indexing. Further work should compare it directly with a prespecified interaction model across new queries and repeated independent model draws. The open-access procedure failed the two-sample follow-up rule. Neither endpoint showed strictly increasing gains across all checkpoints. The data support a bounded ability to propose and screen procedures, while the value of repeated feedback and the reliability of reversal decisions remain unresolved.

[Full estimates](holdout.csv) · [Rejected alternatives](discarded.csv) · [History contrasts](no_trial_history/comparison.csv) · [Questions and decisions](leads.json) · [Reproduction and usage](README.md)
