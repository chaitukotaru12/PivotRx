# PivotRx

PivotRx is an AI research agent for clinical development. It has two modes:

- **Failure analysis.** Start from a drug that recently failed in clinical trials and work out
  **what failed, why, and what might have made it succeed**.
- **Indication targeting.** Start from an indication and assess **whether it is worth going after**,
  on four gates: unmet need, tractability, competition, and published probability of success.

Both read primary sources:

- **ClinicalTrials.gov** (API v2): trial design, doses, endpoints, status, the sponsor's stated
  reason for stopping, and posted results
- **PubMed** (NCBI E-utilities): peer-reviewed papers, abstracts, retraction flags
- **Europe PMC**: open-access full text, so it can read a paper's Discussion and Limitations
- **Open Targets Platform** (GraphQL API, no key): target–disease association evidence, human
  genetics, tractability buckets, and the drugs already in each indication
- **openFDA** (no key): the Drugs@FDA approval record (application numbers, approval dates,
  review priority, links to the FDA's own letters) and the approved US label, so "what is already
  approved" comes from the agency rather than from a press release
- **FDA and EMA news feeds** (no key): the regulators' own announcements, including EU opinions
  and withdrawn applications
- **ScienceDirect** (Elsevier), optional: turned on when you add a free Elsevier API key
- **Web search**, optional and on by default: press releases and regulatory news, which explain a
  failure months before any paper does (always labelled as company statements or news)

Claude (Anthropic's model) decides what to search, reads the results, and writes a structured
report for drug-development professionals. In failure mode: program snapshot, the data, failure
hypotheses weighed against evidence, what the field shows, prioritized recommendations, open
questions and sources. In targeting mode: a gate-by-gate assessment, a go/no-go view, and an
explicit statement of what the assessment does not cover.

**It cites only what it retrieved.** Every PMID, NCT number, DOI, Ensembl gene id, disease term,
ChEMBL id and FDA application number that a search returns is logged. After the report is written, any identifier the agent did not actually retrieve is listed
under a "Citation check" heading, so an invented or misremembered reference cannot slip through
unnoticed. Each claim is labelled **[Source]** (what a paper or registry says) or **[Inference]**
(the agent's own reasoning).

Sample reports, one from each mode. The page link opens the report as a web page; the PDF is
the one to attach to an email.

- **Failure analysis:** intranasal carbetocin, Acadia's phase 3 COMPASS PWS trial, failed
  September 2025.
  [Read the report](https://chaitukotaru12.github.io/PivotRx/examples/sample-report-carbetocin-ACP-101.html)
  | [PDF](examples/sample-report-carbetocin-ACP-101.pdf)
- **Indication targeting:** second-line diffuse large B-cell lymphoma, CD19/CD20 CAR-T.
  [Read the report](https://chaitukotaru12.github.io/PivotRx/examples/sample-targeting-dlbcl-2l.html)
  | [PDF](examples/sample-targeting-dlbcl-2l.pdf)

Both are also collected on the project page at
[chaitukotaru12.github.io/PivotRx](https://chaitukotaru12.github.io/PivotRx/).

> This is a research aid, not medical, regulatory or investment advice. Check key facts against
> the cited sources before you rely on them.

### What indication targeting does not cover

Two of the six questions a portfolio team asks about an indication cannot be answered from open
sources, so PivotRx does not answer them:

- **Commercial size** (addressable patients, pricing, peak sales)
- **Payer environment** (reimbursement, access, formulary position)

Those sit in paid databases (Evaluate, Citeline, IQVIA, GlobalData) with no open API. The agent is
instructed to refuse those figures outright rather than estimate them, and every targeting report
ends with a section saying so. A plausible-looking market number with nothing behind it is worse
than no number, so there is no "for illustration" mode.

---

## What you need

1. **Python 3.10 or newer.** Check with `python3 --version` (macOS/Linux) or `py --version` (Windows).
   Get it from [python.org/downloads](https://www.python.org/downloads/) if needed.
2. **Access to the Claude API** (a Claude Console account at [platform.claude.com](https://platform.claude.com)).
   API use is billed by Anthropic to that account. It is separate from a claude.ai subscription.
3. Optional: a free [NCBI API key](https://www.ncbi.nlm.nih.gov/account/settings/) (faster PubMed),
   a free [openFDA API key](https://open.fda.gov/apis/authentication/) (`OPENFDA_API_KEY`, a
   higher rate limit; openFDA works without one) and a free
   [Elsevier API key](https://dev.elsevier.com) (turns on ScienceDirect).

## Install

```bash
git clone https://github.com/chaitukotaru12/PivotRx.git
cd PivotRx
```

(Or download the ZIP from GitHub and unzip it.) Then create a private Python environment and install:

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

**Windows (PowerShell)**
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
```

## Sign in to the Claude API

Pick one:

- **Browser sign-in (recommended):** install Anthropic's `ant` command-line tool
  ([instructions](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart); on macOS
  `brew install anthropics/tap/ant`), then run `ant auth login` and approve in the browser. No key to copy.
- **API key:** create one at [platform.claude.com](https://platform.claude.com/keys/api-keys), copy
  `.env.example` to `.env`, and paste it after `ANTHROPIC_API_KEY=`.

The `.env` file is ignored by git, so your keys stay on your machine.

If you use Claude Code on the same computer: when Claude Code warns that its own `/login` is
expiring or has ended, run `/login` there first, or Claude Code may switch to this API sign-in
and bill your Console account.

## Use the app

PivotRx has an app that opens in your web browser, with four pages:

- **Failure analysis:** enter a drug, choose **Standard** or **Thorough** and a spending cap, press
  **Run analysis** and watch each search as it happens, with the estimated cost so far. The report
  appears on screen with its key figures, its estimated cost and a download button.
- **Indication targeting:** enter an indication, optionally a target or mechanism, and get the
  four-gate assessment the same way.
- **Report library:** every analysis run on this computer, searchable.
- **Methodology:** how PivotRx works, its sources and evidence standards (useful for demos).

To rebrand it (name, tagline, company, colours), edit `pivotrx/app/branding.py`.

**Windows:** the first time, double-click **`PivotRx.bat`** in the PivotRx folder. It installs the
app's parts (a minute or two), puts a **PivotRx icon on your desktop**, and opens the app in your
browser at `http://localhost:8501`.

After that, just double-click the PivotRx icon on your desktop. The black window starts minimized
in the taskbar; leave it there while you use the app, and close it to stop PivotRx. If you delete
the icon, double-clicking `PivotRx.bat` puts it back.

**macOS / Linux:** with the environment active (see Install), run once:

```bash
pip install -e ".[app]"
```

then start it any time with:

```bash
pivotrx-app
```

The app runs on your own computer and only your computer can open it. It uses the same
`.env` sign-in as the command line, and saves reports to the same `reports` folder.

## The files a report is saved as

Every run writes the same report three ways into the `reports` folder:

| File | What it's for |
|---|---|
| `<subject>-<date>.md` | The source of truth: plain text, easy to diff and quote |
| `<subject>-<date>.html` | A styled page for reading and sending. Sections fold, tables sort, evidence labels explain themselves on hover. One self-contained file with nothing to load from the internet |
| `<subject>-<date>.pdf` | The same layout, flattened, for sending to someone or putting in a repository |

Both open on a summary page: the bottom line, what the report cites, how its claims divide
between sources and the agent's own reasoning, and a card for each gate or main section.
The detail and the full source list follow.

Every figure on that summary is a count of what is on the page. There are no scores,
ratings or confidence gauges, because the agent does not produce them, and a number with
nothing behind it is the one thing a reader of a research report should not trust.

The app offers all three as downloads under each report.

To make the readable files for a report you already have, with no API key and no new run:

```bash
pivotrx --render reports/carbetocin-2026-12-18.md
```

PDF support is optional. Install it with `pip install -e ".[pdf]"`; on Windows `PivotRx.bat`
does it for you. Without it you still get the markdown and the HTML, and a browser's
**Print to PDF** turns that HTML into the same thing.

### Publishing a report so other people can read it

An HTML file sitting in a repository shows as source code, not as a page. GitHub Pages
serves it as a page instead. This repository is set up for that: Pages builds from `main`,
folder `/ (root)`, and `.nojekyll` tells GitHub to serve the files as they are.

To publish a report, copy its three files into `examples/` and push:

```bash
cp reports/my-report.md reports/my-report.html reports/my-report.pdf examples/
git add examples/my-report.* && git commit -m "Add a sample report" && git push
```

A minute later the page is live at
`https://chaitukotaru12.github.io/PivotRx/examples/my-report.html`, and the PDF sits beside
it at `.../examples/my-report.pdf`. `index.html` at the root is the project's front page and
lists the samples; edit it when you add one.

The page carries its own styling and script inside the one file and loads nothing from
anywhere else, so it works the same from a folder, an email attachment or a published site.

## Run it from the command line

```bash
pivotrx "carbetocin ACP-101"
```

Add context to steer it, for example a trial name or date:

```bash
pivotrx "carbetocin" --context "Acadia, phase 3 COMPASS PWS, September 2025"
```

For indication targeting, pass `--indication` instead of a drug:

```bash
pivotrx --indication "ulcerative colitis"
pivotrx --indication "ulcerative colitis" --target "TYK2"
```

You'll see each search as it happens. The report prints at the end and is saved to
`reports/<subject>-<date>.md`, and the estimated cost of the run is printed at the end. A typical
run makes 10 to 25 searches and takes a few minutes.

Options:

| Option | What it does |
|---|---|
| `--indication "..."` | Run indication targeting instead of failure analysis |
| `--target "..."` | A target or mechanism to assess within that indication (with `--indication`) |
| `--context "..."` | Extra hints (sponsor, trial name, date; or a modality or patient segment) |
| `--level standard\|thorough` | `standard` (default) uses Claude Sonnet 5.5; `thorough` uses Claude Opus 5.5 and costs more |
| `--max-cost DOLLARS` | Spending cap in US dollars (default $1.50 standard, $4.00 thorough; `0` for none) |
| `--no-web` | Turn off web search (registries, journals, openFDA and the regulator feeds only) |
| `--max-steps N` | Cap on search rounds (default 25) |
| `--effort low\|medium\|high\|xhigh\|max` | How hard Claude thinks. Default `medium` at standard, `high` at thorough |
| `--model NAME` | Use another Claude model instead of the level's |
| `--out FOLDER` | Where to save reports (default `reports`) |
| `--render REPORT.md` | Make the `.html` and `.pdf` for a report you already have, and stop. No API key needed |

If the `pivotrx` command isn't found, use `python -m pivotrx "..."` instead.

## What it costs

Each run uses Claude API tokens, billed to your Anthropic Console account, plus about one US cent
per web search when web search is on, for up to 14 searches a run. The databases themselves,
openFDA and the regulator feeds included, are free.

- **Standard** (the default) uses Claude Sonnet 5.5 at medium effort. Rough estimate: **US$0.40 to
  $1 per run**.
- **Thorough** uses Claude Opus 5.5 at high effort. Rough estimate: **US$1.50 to $3 per run**.

These are estimates at Anthropic's list prices; a drug with a long trial history costs more. Your
actual bill is what the Anthropic Console shows.

Three things keep runs cheap:

- **Prompt caching.** Each search round re-sends the conversation so far; PivotRx marks it for
  caching, so repeated parts are billed at about a twentieth of the normal rate.
- **A spending cap.** At three quarters of the cap, PivotRx stops searching and writes its report.
  If the cap is reached anyway, it stops and saves a partial report with what it found so far.
- **A search-round limit** (25 by default) works the same way.

Every report records its estimated cost, and the Report library lists it. To spend even less, turn
off web search (`--no-web`, or the switch in the app) or lower the cap.

## Data sources and their terms

| Source | Key needed | Notes |
|---|---|---|
| ClinicalTrials.gov API v2 | No | Public US registry; results posted for many US trials |
| PubMed E-utilities | No (optional key) | NCBI asks for at most 3 requests/second without a key; the agent paces itself |
| Europe PMC | No | Full text only for open-access papers |
| Open Targets Platform (GraphQL v4) | No | Open data under CC0; association scores are evidence weight, not causality |
| openFDA (Drugs@FDA, drug labels) | No (optional key) | Public US data. Holds approvals, not refusals, and the label is US only |
| FDA and EMA news feeds | No | The regulators' own announcements; recent items only |
| ScienceDirect | Yes, `ELSEVIER_API_KEY` | Metadata and DOIs only; the agent reads abstracts via PubMed/Europe PMC. Elsevier's [API terms](https://dev.elsevier.com/policy.html) apply, and some content needs an institutional token (`ELSEVIER_INSTTOKEN`) |
| Web search | No | Run by Anthropic; results are labelled company statements or news |

## How it works

```
pivotrx/
  cli.py        command line
  app/          the browser app (Streamlit): branding.py, ui.py, and one file per page in views/
  reports.py    saving and listing reports
  agent.py      Claude + tools in a loop (Anthropic Python SDK tool runner), citation check
  tools.py      tool definitions Claude can call
  sources.py    API clients: ClinicalTrials.gov, PubMed, Europe PMC, Open Targets, openFDA,
                the FDA and EMA news feeds, ScienceDirect
  benchmarks.py the published phase-transition table, as data
  prompts.py    instructions: workflow, evidence rules, report format, for both modes
```

Both modes run through the same loop in `agent.py` and the same cost controls. They differ in the
system prompt and the set of tools each is given.

### The four gates

| Gate | What it answers | Where the evidence comes from |
|---|---|---|
| 1. Unmet need | What is approved already, and what it leaves untreated | ClinicalTrials.gov, PubMed, Europe PMC, Open Targets |
| 2. Tractability | Can the biology be drugged, and does human genetics support it | Open Targets tractability buckets and genetic association evidence |
| 3. Competition | Who else is in this indication, at what phase, on what mechanism | Open Targets clinical candidates, ClinicalTrials.gov |
| 4. Probability of success | The published phase-transition rate for this therapeutic area | Wong, Siah & Lo (2019), carried in `benchmarks.py` |

Gate 4 does not estimate anything. It reports rates transcribed from Wong CH, Siah KW, Lo AW,
*Estimation of clinical trial success rates and related parameters*, **Biostatistics** 2019;20(2):273–286
(PMID 29394327), with the corrections from its corrigendum (PMID 30445524), which fixed the
Phase 2→3 columns. If PivotRx has no published row for a therapeutic area, it says so rather than
interpolate one. Two rows the paper itself reports inconsistently are deliberately left out.

The model uses adaptive thinking and, if Anthropic's safety system declines a turn, the API retries
it on a fallback model automatically.

## Tests

```bash
pip install -e ".[app,dev]"
pytest -q
```

The tests run offline against sample responses and need no keys. The app test is skipped if
Streamlit isn't installed.

## Limitations

- Very recent failures may have no paper yet; the report then leans on press releases, which it
  labels **[Company]**, and on regulator announcements, which it labels **[Regulator]**. Neither
  is peer-reviewed, and an announcement reports a result rather than establishing one.
- Drugs@FDA holds approvals. A complete response letter, an advisory committee outcome or an
  application withdrawn before approval is not in it, so PivotRx is told that finding nothing
  there is not evidence of a rejection, and to search the news for decisions of that kind.
- The regulator news feeds carry only recent items, and each answer says how far back the feed
  reached. An older decision is reachable only through web search, and if that finds nothing the
  report says the decision could not be verified.
- There is no EU approvals database here, only EMA's news and opinion feeds: openFDA is US only.
- Paywalled papers: the agent reads abstracts, not full text.
- Posted results on ClinicalTrials.gov are summarized (first few outcome measures).
- The recommendations are reasoned hypotheses, not proof. They are only as good as what was retrievable.
- Indication targeting gives no market size, price, patient count or payer view, by design (see above).
- An Open Targets association score is a weight of evidence, not a claim of causality, and a
  tractability bucket says a target can be reached, not that reaching it works.
- Published phase-transition rates are historical averages over a therapeutic area. They are a
  reference point for one programme, not a prediction about it.
- The PDF is drawn with the standard PDF fonts, which cover Latin-1 and no more. A few symbols
  are swapped for ones those fonts can draw, so a true minus sign becomes a hyphen and `≤`
  becomes `<=`. This is deliberate: an unswapped character comes out as a blank box, which
  would turn a negative result into a positive-looking one. The `.md` and `.html` keep the
  originals.

## License

MIT. See [LICENSE](LICENSE).
