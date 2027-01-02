# VenusFactory2

[Open the workspace](https://venusfactory.bio/en/agent/chat) · [Model Plaza](https://venusfactory.bio/en/models) · [Databases](https://venusfactory.bio/en/databases) · [Manual](docs/wiki/Home.md) · [Install locally](docs/installation.md) · [中文](README_CN.md)

VenusFactory2 brings protein records, published evidence and predictive models into one workspace.
Ask a question in **Agent**, develop and evaluate a method in **Scientist**, or assemble a literature report in **Researcher**.

[![VenusFactory2 homepage with the three research modes and the structure of green fluorescent protein](docs/images/home.jpg)](https://venusfactory.bio/en)

## Start with a protein

Open [Agent](https://venusfactory.bio/en/agent/chat?mode=agent) and try this without uploading a file.

> Look up PDB 1GFL. Which protein and organism does the entry describe? Give me the PDB link, the associated UniProt accession and the paper that reported the structure.

Follow up in the same chat to save the records as a table. For a longer investigation, choose the mode that fits the output you need.

| Mode | A question to try | What to inspect |
| --- | --- | --- |
| [Agent](docs/manual/en/agent.md) | Which annotations agree across UniProt and InterPro? | Source records, tool results and files from the conversation |
| [Scientist](docs/manual/en/scientist.md) · **local only** | Compare keyword ranking methods on my protein literature collection. Hold out entire journals and retain failed attempts. | The baseline, code revisions, evaluation results and project ZIP |
| [Researcher](docs/manual/en/researcher.md) | Review the evidence for the structure of green fluorescent protein. Separate experimental observations from predictions. | A report by topic, references, source excerpts and supporting files in a research package |

In Researcher, you can attach up to 12 supporting files per report. Upload a paper (PDF), table (CSV, TSV or XLSX) or notes (TXT, MD or JSON) alongside the target protein.

<details>
<summary>Preview the workspace and choose a language model</summary>

![A new Agent conversation with the mode, harness and language model selectors](docs/images/chat-workspace.jpg)

The **harness** runs the agent. The **language model** handles the conversation.
Choose a supported combination below the message box. Protein models are available through tools and Model Plaza.
To switch languages inside the workspace, open **Settings** at the bottom left.

</details>

## Find a model or a source

[Browse by function](https://venusfactory.bio/en#supported-models) to find a task such as solubility or cellular localization.
A single model card can group several backbones. For example, [DLKcat](https://venusfactory.bio/en/models?q=DLKcat)
groups models trained by Factory on the DLKcat dataset. Open a version to check its data source and backbone.

<!-- catalog:start -->

| Resource | Count | Coverage |
| --- | ---: | --- |
| [Server model variants](https://venusfactory.bio/en/models?source=platform&kind=model) | **145** | 68 fine-tuned, 22 pretrained, 55 backbones |
| [Inference enabled](https://venusfactory.bio/en/models?source=platform&kind=inference) | **88** | Subset of the variants above marked ready for inference on 2026-12-30 |
| [Analysis and search tools](https://venusfactory.bio/en/models?source=platform&kind=tool) | **25** | Counted separately. [VenusMine](docs/manual/en/settings.md) requires a local installation. |
| [Pfam profiles](https://venusfactory.bio/en/models/profiles) | **871** | 12 fixed panels covering 1,164 human UniProt records |
| [Data resources](https://venusfactory.bio/en#databases) | **16** | Includes UniProt, PDB, InterPro and Open Targets |
| [Literature sources](https://venusfactory.bio/en#literature) | **6** | PubMed, Europe PMC, OpenAlex, Semantic Scholar, arXiv, bioRxiv |

<!-- catalog:end -->

The [hosted catalog snapshot](frontend/src/lib/hostedCatalog.json) counts each server variant once.
An inference flag records the configuration of that version. To see the current list,
expand **Resource directory** on the [homepage](https://venusfactory.bio/en#catalog) and select **Check models & tools**.
You can also [check both README tables against Model Plaza](docs/development.md#keep-the-repository-front-page-current)
without running a prediction.

Agent can query enabled sources by name. RCSB and PDBe count as one PDB archive.

- **Pfam profiles** score fixed reference panels in your browser. Each profile has its own parameters. Scores are in bits, and this view accepts no custom sequences. [Scoring and provenance](docs/development/pfam-browser-library.md) · [CSV](https://venusfactory.bio/assets/pfam.csv) · [JSON](https://venusfactory.bio/assets/pfam.json)
- **[Start PLMs](https://venusfactory.bio/en/models/training)** groups Train, Evaluation and Custom Prediction. Use the local app to load your own checkpoint.
- **[RSI Plaza](https://venusfactory.bio/en/models/rsi)** shows projects after an operator publishes them. Each published case offers a report and code for download. Agent and Researcher cannot invoke these cases as tools.

<details>
<summary>Preview the Model Plaza filters and model cards</summary>

![Model Plaza showing tasks, model cards and backbone choices](docs/images/model-plaza.jpg)

</details>

## How Scientist uses feedback

Give Scientist a research question, data and a budget. It sets a baseline, runs a proposed method
and uses evaluation results and failures to plan the next revision. Inspect the parent experiment and
scores for each revision. An independent review checks a proposed release and its reproducibility.
A run can stop at a checkpoint without a reviewed result. [Project review and publication](docs/development/model-publication.md)

We study **recursive self-improvement (RSI)** on protein literature. Can an agent learn more
from the same number of new observations? Does it improve at accepting, declining or
reversing a revision?

| Task | Finding |
| --- | --- |
| [Select indexing terms from abstracts](docs/rsi/curation-adaptation/RESULTS.md) | With correctly paired feedback, the fifth proposal beat the first on average in both assessments. The rule actually used trailed the fifth proposal in both. |
| [Choose mistakes to show the next editor](docs/rsi/return-evidence/RESULTS.md) | On 1,048 new article pairs, the fifth generation failed to improve the final ranking over the first on either task. |
| [Forecast Europe PMC full-text and supplement flags](docs/rsi/evidence-availability/RESULTS.md) | Across five generations, the full procedure improved on full-text flags and lost accuracy on supplements. Reviewers did not reliably improve when given the same options. |
| [Transfer to Crossref text-mining link flags](docs/rsi/deposit-coverage/RESULTS.md) | On 143 new journal groups, the fifth generation beat the first but trailed a simple empirical Bayes update. The benefit of feedback over receiving no report remained uncertain. |
| [Predict changes in eLife assessments](docs/rsi/assessment-changes/RESULTS.md) · [Forecast adjustments](docs/rsi/assessment-changes/corrections/README.md) | On 230 later papers, the gain from four observations fell from the first to the fifth draft. The fifth reviewer beat a simple rule based on past errors. Its advantage over the first reviewer remained uncertain. |
| [Forecast preprint revisions](docs/rsi/revision-alerts/RESULTS.md) | The independence check excluded all 194 revisions among 1,093 development candidates. The study stopped before fitting. |
| [Revisit the forecast in two new fields](docs/rsi/revision-transfer/RESULTS.md) | Development checks passed. Three reservations failed before a model turn started. All 960 test papers remain unscored. |

These studies cover literature retrieval, record coverage, editorial assessments and preprint revisions.
They leave protein property prediction and laboratory outcomes untested. The online policy is unchanged.

[Research guide and offline checks](docs/rsi/README.md) · [Studies and findings](docs/rsi/STUDIES.md) · [Europe PMC after G3](docs/rsi/evidence-availability/AFTER_G3.md) · [Learning from mistakes](docs/rsi/evidence-availability/CREDIT.md) · [Inspect a review step by step](docs/rsi/evidence-availability/READBACK.md)

## Online or local?

The [online defaults](docs/online-access.md) below apply per browser visitor. Both daily allowances reset at midnight in `Asia/Shanghai`. To check your balance, open **Settings → Extra allowance (Feedback)**.

| Capability | [Web server](https://venusfactory.bio/en) | Local installation |
| --- | --- | --- |
| Research modes | Agent and Researcher | Agent, Scientist and Researcher |
| New conversations | 3 per day across Agent and Researcher | No daily platform limit |
| Model predictions | 20 per day across Model Plaza, Agent and Researcher | No daily platform limit |
| Language models | Free routes enabled by the operator | Configured providers and compatible harnesses |
| File uploads | Up to 10 MiB per file | No application limit per file |
| Protein language model fine-tuning | ESM2-8M within the online budget | Installed backbones and available hardware |
| Evaluate or predict with your own weights | Local only | Supported |
| File library | Local only | Browse uploaded and generated files |

Starting a Researcher report counts as one new conversation. A follow-up in an Agent chat uses no extra conversation credit. Both can use prediction credits when they run metered models.

## Run locally

Use Linux or WSL2, Git, Python 3.10+ and outbound HTTPS. After cloning, run `plan` to
preview the installation. The next command sets up Python 3.12, the web interface,
built-in search and DeepSeek Harness. It also downloads a pinned library of third-party
scientific skills. The [installation guide](docs/installation.md#skip-the-third-party-skills-library)
explains how to skip that download. Install protein model runtimes and weights separately as needed.

```bash
git clone --depth 1 https://github.com/ai4protein/VenusFactory2.git
cd VenusFactory2
python3 install_full.py plan --components harnesses --harnesses deepseek-harness
python3 install_full.py --components harnesses --harnesses deepseek-harness
.venv/bin/python scripts/serve.py --mode local --port 7861
```

Open [127.0.0.1:7861](http://127.0.0.1:7861). In **Administration → Environment → LLMs**, configure a provider
and an accessible model ID. Restart the backend and workers, then open a new conversation.
The [provider guide](docs/model-providers.md) covers the default free routes, private APIs and
compatibility with Codex, Kimi Code, DeepSeek Harness and Claude Code.

[Installation and checks](docs/installation.md) · [Model runtimes](docs/model-runtimes.md) · [PBS or Slurm](docs/local-clusters.md) · [Developer guide](docs/development.md)

## License and citation

The [project license](LICENSE) permits non-commercial use. Individual models and tools retain their own licenses.
For questions, contact [the maintainers](mailto:tanyang.august@sjtu.edu.cn).
See [all project citations](docs/CITATION.md) or copy the [VenusFactory2 preprint](https://arxiv.org/abs/2603.27303) entry below.

```bibtex
@article{tan2026venusfactory2,
  title={Self-evolving AI agents for protein discovery and directed evolution},
  author={Tan, Yang and Zhang, Lingrong and Li, Mingchen and Yu, Yuanxi and Zhong, Bozitao and Zhou, Bingxin and Dong, Nanqing and Hong, Liang},
  journal={arXiv preprint arXiv:2603.27303},
  year={2026}
}
```
