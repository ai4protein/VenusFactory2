<!-- Generated compatibility view; edit docs/manual/en/models.md -->

# Model Plaza

## Find a model by function

Open Model Plaza and browse the functional categories or search by model name, protein property or task. There is one catalog, without Quick/Advanced tiers. Models include available pretrained tools and Factory-trained predictors. Scientist projects have their own RSI Plaza.

The catalog can include mutation scoring, protein/residue properties, sequence design, structure-related tools and molecular ADMET. Open a card to see its inputs and parameters. Availability depends on enabled tools, weights and dependencies; an entry in the catalog is not a promise that it can run on every deployment.

## Compare Pfam profiles in the browser

Open **Pfam profiles** in Model Plaza. Each entry uses its own profile hidden Markov model. The library lists the current count separately from server models and lets you download the catalog as CSV or JSON. Scoring runs in your browser without a login or server quota.

1. Search for `PF00041`, `IPR003961` or a gene name. Filter by biological topic and entry type. Use the up and down arrow keys to move between models, including across pages. Press Enter to choose a reference protein.
2. Select a reviewed human UniProt record from the model’s fixed panel. For example, `PF00041` uses 229 records, including `P02751`. The first run for that panel downloads and verifies about 1.24 MB. Other panels have different records and download sizes.
3. Choose **Score panel** to see the selected score, panel median and rank. Switch records to compare scores from the same run. Run again after changing profiles. The browser compares only the listed records and does not accept sequence uploads.
4. Download the CSV for all scores, cross-reference labels and the bundle checksum. If the connection fails, retry over a secure connection.

Scores in bits quantify a single local match relative to a background model. The panels were selected using known annotations. Compare ranks within the same model and panel. A missing cross-reference does not establish absence of a domain. Europe PMC counts citations of the paper linked by InterPro. Open **Scoring, versions and licenses** to inspect the sources.

## Run a tool directly

1. Open a model matching the biological question.
2. Supply the required sequence, structure, table or small-molecule input.
3. Review adjustable parameters. Use advanced settings when you need chain selection, sampling or another model-specific option.
4. Submit once and follow the job. Inspect its result files and preserve the job number for follow-up.

Disabled cards remain visible online. Their availability hint explains why they cannot be used. Choosing another Chat mode does not bypass an administrator's tool switch.

## Custom models and RSI cases

Use the training, prediction and evaluation entries for your own models. A private model does not become public just because training finishes. Public release requires operator approval after an email application; the model records the author email.

Ask Agent to find an enabled platform model and inspect its scope. Open [RSI Plaza](./RSIPlaza.md) to preview Scientist case repositories and download their project packages.

## Leaderboards

Model Plaza includes VenusX and a ProteinGym entry/link. Compare evaluation task and dataset before interpreting rankings; leaderboard positions do not guarantee performance for your protein or assay.

## Where models come from

- **Pretrained methods**: ProSST, ProtSSN, ESM-1v, ProteinMPNN and LigandMPNN use upstream methods and checkpoints.
- **Factory-trained models**: a name such as **DeepSol · ESM2-650M** identifies a dataset-specific predictor and its backbone. Different datasets can produce different models from the same backbone.
- **RSI cases**: Scientist-developed models and methods appear separately in RSI Plaza as repository previews and ZIP downloads. They are not executable Model Plaza entries or Agent/Researcher tools. Private results remain visible only to their owner.

Use function and search to find a model; use its type and source to understand how it was produced. Agent can search available tools and read the same manual when you need help.

## Installing models

For complete local setup use `python3 install_full.py`; `--components external,factory,rsi,harnesses` selects optional families. Database/web search and public protein services are built in. `--rsi-library` selects existing research artifacts for Scientist and case browsing; it does not register prediction tools in Agent or Researcher.

`python3 initialize.py install` prepares a small Python environment. Add `--dependencies platform --stages environment,frontend` for the Web service; `--tools proteinmpnn,ligandmpnn`, `--harnesses deepseek-harness,codex`, or `--factory-preset demo` installs only that component. Use `doctor` with the same component flags to check it. Downloads and environments are separate from source.
