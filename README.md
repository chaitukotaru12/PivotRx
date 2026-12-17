# PivotRx

PivotRx is an AI research agent that starts from a drug that recently failed in clinical trials and works out
**what failed, why, and what might have made it succeed**, using primary sources:

- **ClinicalTrials.gov** (API v2): trial design, doses, endpoints, status, the sponsor's stated
  reason for stopping, and posted results
- **PubMed** (NCBI E-utilities): peer-reviewed papers, abstracts, retraction flags
- **Europe PMC**: open-access full text, so it can read a paper's Discussion and Limitations
- **ScienceDirect** (Elsevier), optional: turned on when you add a free Elsevier API key
- **Web search**, optional and on by default: press releases and regulatory news, which explain a
  failure months before any paper does (always labelled as company statements or news)

Claude (Anthropic's model) decides what to search, reads the results, and writes a structured
report for drug-development professionals: program snapshot, the data, failure hypotheses weighed
against evidence, what the field shows, prioritized recommendations, open questions and sources.

**It cites only what it retrieved.** Every PMID, NCT number and DOI that a search returns is
logged. After the report is written, any identifier the agent did not actually retrieve is listed
under a "Citation check" heading, so an invented or misremembered reference cannot slip through
unnoticed. Each claim is labelled **[Source]** (what a paper or registry says) or **[Inference]**
(the agent's own reasoning).

See a sample report: [examples/sample-report-carbetocin-ACP-101.md](examples/sample-report-carbetocin-ACP-101.md)
(intranasal carbetocin, Acadia's phase 3 COMPASS PWS trial, failed September 2025).

> This is a research aid, not medical, regulatory or investment advice. Check key facts against
> the cited sources before you rely on them.

---

## What you need

1. **Python 3.10 or newer.** Check with `python3 --version` (macOS/Linux) or `py --version` (Windows).
   Get it from [python.org/downloads](https://www.python.org/downloads/) if needed.
2. **Access to the Claude API** (a Claude Console account at [platform.claude.com](https://platform.claude.com)).
   API use is billed by Anthropic to that account. It is separate from a claude.ai subscription.
3. Optional: a free [NCBI API key](https://www.ncbi.nlm.nih.gov/account/settings/) (faster PubMed)
   and a free [Elsevier API key](https://dev.elsevier.com) (turns on ScienceDirect).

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

PivotRx has an app that opens in your web browser, with three pages:

- **New analysis:** enter a drug, choose **Standard** or **Thorough** and a spending cap, press
  **Run analysis** and watch each search as it happens, with the estimated cost so far. The report
  appears on screen with its key figures, its estimated cost and a download button.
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

## Run it from the command line

```bash
pivotrx "carbetocin ACP-101"
```

Add context to steer it, for example a trial name or date:

```bash
pivotrx "carbetocin" --context "Acadia, phase 3 COMPASS PWS, September 2025"
```

You'll see each search as it happens. The report prints at the end and is saved to
`reports/<drug>-<date>.md`, and the estimated cost of the run is printed at the end. A typical
run makes 10 to 25 searches and takes a few minutes.

Options:

| Option | What it does |
|---|---|
| `--context "..."` | Extra hints (sponsor, trial name, date) |
| `--level standard\|thorough` | `standard` (default) uses Claude Sonnet 5.5; `thorough` uses Claude Opus 5.5 and costs more |
| `--max-cost DOLLARS` | Spending cap in US dollars (default $1.50 standard, $4.00 thorough; `0` for none) |
| `--no-web` | Turn off web search (only registries and journals) |
| `--max-steps N` | Cap on search rounds (default 25) |
| `--effort low\|medium\|high\|xhigh\|max` | How hard Claude thinks. Default `medium` at standard, `high` at thorough |
| `--model NAME` | Use another Claude model instead of the level's |
| `--out FOLDER` | Where to save reports (default `reports`) |

If the `pivotrx` command isn't found, use `python -m pivotrx "..."` instead.

## What it costs

Each run uses Claude API tokens, billed to your Anthropic Console account, plus about one US cent
per web search when web search is on. The databases themselves are free.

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
| ScienceDirect | Yes, `ELSEVIER_API_KEY` | Metadata and DOIs only; the agent reads abstracts via PubMed/Europe PMC. Elsevier's [API terms](https://dev.elsevier.com/policy.html) apply, and some content needs an institutional token (`ELSEVIER_INSTTOKEN`) |
| Web search | No | Run by Anthropic; results are labelled company statements or news |

## How it works

```
pivotrx/
  cli.py      command line
  app/        the browser app (Streamlit): branding.py, ui.py, and one file per page in views/
  reports.py  saving and listing reports
  agent.py    Claude + tools in a loop (Anthropic Python SDK tool runner), citation check
  tools.py    tool definitions Claude can call
  sources.py  API clients for ClinicalTrials.gov, PubMed, Europe PMC, ScienceDirect
  prompts.py  instructions: workflow, evidence rules, report format
```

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

- Very recent failures may have no paper yet; the report then leans on press releases, which it labels.
- Paywalled papers: the agent reads abstracts, not full text.
- Posted results on ClinicalTrials.gov are summarized (first few outcome measures).
- The recommendations are reasoned hypotheses, not proof. They are only as good as what was retrievable.

## License

MIT. See [LICENSE](LICENSE).
