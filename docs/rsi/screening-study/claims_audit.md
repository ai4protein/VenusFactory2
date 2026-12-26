# Evidence audit for the VenusFactory2 manuscript

An AI agent prepared this internal evidence crosswalk. It has no external peer-review status. The review used a local LaTeX snapshot and published study reports, protocols and aggregate tables. It excluded the ongoing screening experiment, all model-call records and external services. The checks below establish correspondence between documents, denominators and aggregate statistics. They do not reproduce historical protein fits or independently certify their raw measurements.

**Editorial judgment.** Retain the distinction between access to earlier programs and improvement in the procedure that generates or selects them. The two additional studies provide direct evidence that search state and admission decisions can change after feedback. Neither supplies the missing evidence that the capacity for improvement grows across generations. The most informative result is the divergence among proposal quality, retained performance and decision regret.

## Manuscript claims and their limits

M denotes `0main.tex` and S denotes `supplementary.tex` in the local `bib-art/evolution/article` snapshot. Line numbers are one-based. File hashes appear below.

| Anchor | Evidence to retain | Qualification for publication |
|---|---|---|
| M 8, 35–62, 166–177, 247. S 21–29, 59–65 | Of 2,048 assignments, 1,544 passed development and 1,177 reached final scoring. The final comparison gives 115 lower, 114 tied and 948 higher errors. | The denominators reconcile. The 504 development failures and 304, 33 and 30 subsequent losses sum to 871. The 115 wins represent 5.6% of assignments and 9.8% of scored models. The comparator minimizes final error retrospectively. Distinct assignments can reuse the same implementation. M 36 reports 77 program hashes. |
| M 74–89, 158, 180–182, 248. S 180, 203–211, 224–226, 257 | Access to plant programs coincided with lower errors for some yeast recipients. The strict count was eight improvements in each comparison on ten complete recipients. | Keep the 16 assigned recipients, ten complete cases and 11 pairwise comparisons distinct. Numerical tolerance reduces the two counts to six and seven. The selected-pair minus all-four mean changes sign across subsets. The 98.0% and 78.7% contributions of P52489 concern new nonlinear fits. Source identity supports direct reuse for P39993, whose RMSE changed from 0.1183 to 0.1180. Source access alone does not identify its causal contribution. |
| M 8, 29–33, 91–100, 185–212, 249. S 399, 402–409, 433–449, 463–482 | The PDBe experiment did not meet the sustained-improvement criterion. The G4 advantage over frozen search was −0.0013411, adjusted interval [−0.0034128, 0.0001492]. All four increments were negative. | State the sign directly. Mean Brier loss rose from 0.2284 to 0.2298. The 64 paired searches share 691 X-ray and 632 EM studies. The bootstrap resamples both trajectories and studies. The policy is numerical and the targets are reported resolution thresholds. These observations cannot establish an improvement in an LLM or a protein property. |
| M 104–140, 160, 206–212, 250. S 475–477, 489, 505–526 | Three of 116 provisional acceptances were reversed. Only one reversal immediately helped. The G4 benefit of enabling reversal averaged 0.000233 and changed to −0.000076 on omitting seed 345. | The omission is exploratory. The immediate parent–candidate comparison and the subsequent path with reversal disabled answer different questions. Keep the three affected trajectories visible. The three adjusted G4 decision comparisons all include zero. |
| M 142–149, 215. S 265–279, 288–310 | Historical Europe PMC screening showed a cumulative gain of −0.000769. On the later 622-article protein-engineering cohort the G0–G4 gain was +0.00214328, adjusted interval [0.00015829, 0.00551132]. | The endpoint is the indexed publication type *Review*. The four successive intervals all reach or cross zero. The forecast was fitted using earlier outcomes and then fixed. The forecast comparison also changed the available evidence. The two cohorts cannot be treated as repeated measurements of a single learning curve. |
| M 148–152, 215–219. S 313–317, 322–337, 366–391 | An exploratory rule selected 15 of 75 eligible reversals. Two helped the stability-topic endpoint and 13 harmed it. | The 75 decisions came from 52 seeds in a separate cohort. All 75 changes had originally been retained. Subsequent decisions stayed on the original path. This is a conditional replay of single choices, with unadjusted intervals. The stability topic denotes article indexing. No molecular stability was measured. |

## Evidence added by the later public studies

Below, F denotes [the feedback study](../feedback-study/results.md) and D denotes [the decision study](../decision-study/results.md). All numerical effects in this section are in **millionths of Brier loss**. Parentheses give journal-clustered standard errors, conditional on the fitted searches. They are different from the multiplicity-adjusted interval endpoints in the manuscript. A positive contrast favours the named intervention. For regret itself, smaller values are preferable.

### F. Showing trial history to the proposer

The [plan](../feedback-study/PROTOCOL.md), lines 3–23, and F 7–15 describe 6,600 articles, four tasks and eight paired paths. The outcomes were indexed references and supplementary material. The original query list was amended after checking availability, as documented on lines 13–17. Both evaluators updated their margins. The intervention was access to the trial record in addition to current state.

* **Primary experiment.** Of 56 requests, one repeated a procedure, 30 failed the gate and 25 were rolled back. Both arms retained the founder throughout. The G4 retained contrast is structurally zero. The proposal contrast was +24.71 (467.23), and its change from G2 was −1,304.77 (1,234.11). These are separate outcomes. F 22–31, 81 and [contrasts.csv](../feedback-study/contrasts.csv), lines 2–6.
* **Conditional comparison.** On 55 valid proposals the adaptive rule had an estimated advantage of −430.49 (165.41) relative to the earlier rule. A separate fixed-risk replay altered retention once. This limits attribution to learning the risk estimate. F 31–43 and [action_contrasts.csv](../feedback-study/action_contrasts.csv), lines 2–4.
* **Exploratory follow-up.** The earlier admission rule retained six changes in 28 new requests. The G4 visible-history advantage was −172.89 (544.50) on the first 600 records and +817.76 (724.67) on 300 additional records. The latter difference largely reflected worse masked performance. The same fitted paths were scored twice. The extra articles do not provide additional independent model draws. F 51–73, [initial contrasts](../feedback-study/original/contrasts.csv), line 5, and [reserve contrasts](../feedback-study/reserve/original_contrasts.csv), line 5.

### D. Updating admission from delayed errors

The [plan](../decision-study/PROTOCOL.md), lines 7–35, and D 7–17 define the intervention. Both arms receive their own histories. One updates six bounded adjustments after delayed evaluation and the other keeps those adjustments at zero. Both can change their rankers and the threshold inherited by future proposals. The four tasks concern a PDF flag and a citation count of at least five across two panels. The 9,000 articles were indexed retrospectively. Citation age and the retrieval date matter.

* **Live paths.** The learning arm’s G4 retained advantage was +747.08 (543.96), whereas its proposal-gain contrast was −1,757.83 (526.44). Each proposed gain uses that path’s current parent. Excluding the B citation task yields a descriptive retained mean of −327. Among 48 learning-arm decisions, replaying the frozen adjustment on the same proposals changed retention three times. One switch helped and two hurt. The mean reduction in regret was −6.59 (16.70). D 25–41, 45–57, [contrasts.csv](../decision-study/contrasts.csv), lines 2–5, and [errors.csv](../decision-study/errors.csv), line 6.
* **Planned transfer.** All 12 fresh proposals increased loss on the 2025 records. Every version avoided all losses. The primary G4 versus G0 reduction in regret was exactly zero. This sample gives no opportunity to recover a missed beneficial proposal. Three learners and five versions give 180 evaluations of 12 proposals. D 61–63 and [transfer contrasts](../decision-study/transfer/contrasts.csv), lines 2–6.
* **Additional challenge.** The bidirectional comparison was added after observing that ceiling. G2 reduced regret by 60.35 (23.27) relative to G0. The G4 reduction was 0.30 (0.61). All 144 directed evaluations per checkpoint contribute to mean regret, including 18 ties. Accuracy uses only 126 non-ties. The [post hoc baseline analysis](../decision-study/baseline_audit.md), lines 3–24 and 28–46, gives G4 regret of 901.45 versus 628.81 for keeping the parent and 967.56 for requiring two positive gains. Pair reversal makes the constant keep and replace averages identical. The G2–G3 decline disappears when F citations are omitted. These are dependent choices on shared records. D 67–87 and [challenge contrasts](../decision-study/challenge/contrasts.csv), lines 2–6.

## Separation rules for a revision

1. Keep RQ1 acquisition, RQ2 paired protein RMSE, RQ3 frozen-search advantage and RQ4 action regret in distinct analyses. The manuscript’s numerical PDBe learner, its indexed-review experiments, F and D differ in endpoints, weighting, intervention and information available. Equal generation labels or a shared loss function do not justify pooling. Distinct article identifiers also permit shared journals. D’s baseline analysis, line 46, documents this overlap.
2. Identify controls by the quantity held fixed. M 212 uses a frozen search strategy. S 274 holds a fitted forecast fixed. F masks the trial history while retaining current state. D freezes only the additional decision adjustments. A path-level gain, a proposal gain against its own parent and regret on the same alternatives cannot substitute for each other.
3. Preserve separate accounting. M 24 and 166 and S 395–399 specify the historical model alias, harness and budgets. S 367–391 reports six completions in eight rule-generation requests and 73,891 known tokens with one missing count. F 77–85 reports 84 requests and 1,288,443 tokens across two experiments. D 91–102 reports 108 requests and 1,645,438 tokens including the exploratory 12. F and D requested `gpt-6.3-astra` at `ultra` effort. Neither report independently identifies the served checkpoint or price. Do not relabel earlier runs, assume equal token consumption, or compare providers from these records.
4. M 222–225 cites repository revision `26ad8475530617e90ae072c1a1438bf64df02c06` for older screening material and notes that the historical journal snapshot is required. The present audit did not verify that remote revision. A revision adding F or D needs separate versioned links to their plans, aggregates, code and exclusions. Neither study supplies the missing historical snapshot.

## Evidence still needed for a general claim

A broad claim of recursive improvement needs a prespecified terminal test on new proposal streams with both useful and harmful changes. Hold the parent and candidates fixed when comparing decision rules. Separately compare complete adaptive trajectories under matched search opportunities, including simple default rules and a non-LLM optimizer. Test whether a learned rule improves later learning after installation. Repeat across independent task collections and model draws, distinguish adjacent gains from acceleration, and quantify uncertainty at the task and trajectory levels. Record the timing and cost of obtaining feedback, including labels used for rejected candidates.

For a protein-engineering claim, the primary outcome must concern a relevant measurement on externally held-out protein tasks with prespecified comparators and independent validation. Article indexing and deposit metadata support a narrower methods claim. The manuscript’s present caution at M 162 is appropriate. A revised paper could use F and D as separate tests of why local gains and later decisions diverge, preserving the null and adverse outcomes.

## Version record

SHA-256 values below identify the local files as read, including line endings. M and S refer to the article snapshot outside this checkout. The remaining paths are relative to `docs/rsi/` in the development checkout.

| Source | SHA-256 |
|---|---|
| `M 0main.tex` | `1e2bb9e321de02d77a6c0469b488a88f905509e48810ebc7ac922c5d4d5161cd` |
| `S supplementary.tex` | `e8dcc9c81acd419b566778d88408c4ac9c1206998b6eda0e65425a03fdb6054a` |
| `feedback-study/results.md` | `dc23b7a035d58fbf611e3f27da3c52a5c24fb9b24814f38e372cb5416415b09d` |
| `feedback-study/PROTOCOL.md` | `58d95be010240687a70b27287ebac8a28ed80468ee66a606470c3ed86f7283c7` |
| `feedback-study/contrasts.csv` | `81cf245b45729b3479c9eb48e27375bd6e9c1c1d03a3c1ffac5eea27c1f45d05` |
| `feedback-study/action_contrasts.csv` | `712b66376bc52b2a972ead7fc922ef5920c4f5bf1a7c5e79e9182fb10a8718b1` |
| `feedback-study/original/contrasts.csv` | `87d05ec76ef14cb5ec475b37f9db309511a1383f99280d9402d516058993b6bb` |
| `feedback-study/reserve/original_contrasts.csv` | `238fc88865ecd32892101f001723e563e71dbe2f79da3e5f155c2b5815bdf6b4` |
| `decision-study/results.md` | `3ad127c73789a5a51451e3461fb913f9f6342a7bdff71e82fe7556fe4080ecb1` |
| `decision-study/PROTOCOL.md` | `7ee277cd13fbd62d683cd97ebfa287a25004b2103fddfa5caa9ed303593350c0` |
| `decision-study/contrasts.csv` | `b97946d281ecf9c42a03a084a9fe81c86d3c6a8dbe18b39766afaa28802117d4` |
| `decision-study/errors.csv` | `60c30e723102b91745c20e8a21b888ace5a54f0fbac38b64b790b2059808a8b5` |
| `decision-study/transfer/contrasts.csv` | `c57c9e85a04d5449ca539c20ec066449eb163b6e405e77ab31f2be5fa427dc32` |
| `decision-study/challenge/contrasts.csv` | `e37691ef8a8d57fe95df11d96b19b24564413c525c135c8f179235ebd69f0844` |
| `decision-study/baseline_audit.md` | `c0badaab483e28f0c6d6adae2ba6e829bfec055313ca269907801ae0cb0129e6` |
