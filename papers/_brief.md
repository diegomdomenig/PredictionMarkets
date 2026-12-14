# Paper-writing brief (shared by all paper agents, 2026-12-13)

You are writing one of three research papers based on this project's prediction-market research. The papers will
be published as PDFs on the author's personal website, and should be good enough to post on SSRN/arXiv or submit
to a journal. The user's words: **"maximally ambitious ... extremely high quality ... publication level ... with
good visuals."**

The target is the standard of a strong empirical finance or market-microstructure working paper (Journal of
Finance / Journal of Financial Economics / Management Science style): a clear contribution, rigorous and
reproducible empirics, honest inference, and beautiful figures and tables.

## Non-negotiable standards

1. **Every number is recomputed.** Earlier project reports were written by research agents. Treat them as
   leads, not as sources. Every number, table and figure in the paper must be produced by code in
   `papers/<slug>/code/` from the project's data on disk, or from new, small, documented pulls.
   - If you can't reproduce a number from a report, investigate. Either fix it or leave it out, and record the
     discrepancy in `papers/<slug>/NOTES.md`.
   - A `make_all.py` (or similar) must regenerate every figure and table from scratch.
2. **Point-in-time correctness and honest inference.**
   - Respect every pitfall in `reports/Results log.md`, including:
     - Kalshi `close_time` leaks the outcome (use the scheduled end);
     - ESPN lists only goals that stood;
     - stale one-sided quotes.
   - Cluster or bootstrap by event.
   - Use the train/test split by time, and multiple-testing discipline.
   - Report effect sizes with confidence intervals; never p-hacked stars.
   - When an effect appears only in 2026 or rests on a small sample, say so plainly, in the abstract if it
     matters.
   - Null results stated clearly are a contribution. **Never oversell.**
3. **Citations must be real.** Cite only papers you have verified exist: open the paper or its abstract page
   (SSRN / arXiv / NBER / journal / RePEc) and confirm authors, title, year and venue.
   - Keep a log of verified references in `papers/<slug>/NOTES.md`, with URLs.
   - If you can't verify a reference, drop it.
   - Discuss the closest literature properly: what they found, and how we differ.
4. **Figures.**
   - matplotlib, saved as vector PDF;
   - one consistent, restrained style across the paper (serif or clean sans, a colour-blind-safe palette, thin
     lines, no chart junk, labelled axes with units);
   - sized for the page, with every figure readable in grayscale.
   - Prefer few, information-dense figures. Good candidates: calibration (reliability) curves with CIs;
     return-by-price-band plots; horizon term structures; maker/taker decompositions; event-study style
     reaction plots.
   - Every figure gets a self-contained caption.
5. **Typesetting.**
   - LaTeX compiled with Tectonic: `tools/tectonic/tectonic.exe -X compile papers/<slug>/paper.tex`
     (it fetches packages automatically).
   - Use `article` with good typography: `microtype`; `booktabs` tables; `natbib` (author-year) with a `.bib`
     file; `hyperref` with subtle colours; `amsmath`; `siunitx` for aligned numbers; `caption`/`subcaption`;
     `geometry` (1in margins).
   - The title page has the title, author (`\input{../author.tex}`; do not invent another name or
     affiliation), date (December 2026), abstract (about 150–200 words), keywords and JEL codes.
   - Add an acknowledgement footnote stating that data collection, analysis and drafting were assisted by AI
     tools (Anthropic's Claude), and that the author is responsible for all content.
   - Aim for about 20–35 pages including the appendix.
6. **Structure (adapt as needed):**
   - Introduction (motivation, contributions, preview of results, related literature);
   - institutional background (Kalshi mechanics, fees, settlement, data access);
   - data;
   - methodology;
   - results;
   - robustness;
   - discussion (economic interpretation: who loses, who earns, why the mispricing persists, limits to
     arbitrage);
   - conclusion;
   - references;
   - appendix (variable definitions, extra tables, data-collection details, replication instructions).
7. **Strategy disclosure.** Report findings fully and honestly. Do **not** publish an operational trading
   playbook: no exact quoting offsets, no lists of series to quote, no position-sizing rules, no live-trading
   parameters. Aggregate results by category, price band and horizon are fine. When unsure, describe the
   economics, not the recipe.
8. **Data terms.** Do not redistribute raw Kalshi, Polymarket or third-party data. Aggregate statistics and
   figures are fine. Name the public sources and endpoints in the appendix.

## Environment and hard rules

- **Python:** `.venv/Scripts/python`. pandas, pyarrow, numpy, scipy, statsmodels, sklearn, matplotlib.
  Install anything else with `uv pip install --python .venv/Scripts/python.exe <pkg>`.
- **Data on disk:**
  - sports: `data/kalshi/...` (about 2 GB of trades and candles), `data/espn`, `data/polymarket`, `data/mlb`,
    `data/nba` if present;
  - cross-category sample: `data/structure/`;
  - weather: `data/weather/`;
  - nowcast markets: `data/nowcast/`;
  - mentions: `data/mentions/`, `data/kalshi/mentions/`.
  - Existing analysis code is in `analysis/` and `models/`. Reuse it by importing or copying it into your
    `papers/<slug>/code/`. Do not modify the originals.
- **PC load.** Three paper agents run in parallel, and the user's PC is easily overloaded. Run at most one
  heavy process at a time, keep memory under about 4 GB (read parquet columns selectively, process per league
  or chunk), and sample where it doesn't change conclusions.
- **Kalshi API:** `pmlab.kalshi.Kalshi(rate<=2, auth=False)` only, and only for small top-ups. Two scheduled
  recorders already use it.
- **Secrets.** Never read or print anything in `.env` or `secrets/`.
- **Other processes.** Don't touch python processes you didn't start. Don't install scheduled tasks.
- **Git.** Write only inside `papers/<slug>/` (and `papers/_shared/` if you need a style file). Do not commit
  or push; the coordinator does that.
- **Final PDF:** `papers/<slug>/paper.pdf`. Also keep `paper.tex`, `references.bib`, `figures/`, `tables/`,
  `code/` and `NOTES.md` (reproduction notes, a reference-verification log, discrepancies found, and open
  issues).

## Process

1. Read the inputs listed in your prompt, then plan the paper's argument before running any code. What is the
   one-sentence contribution?
2. Rebuild the analysis in `papers/<slug>/code/`. Extend it where it makes the paper stronger, for example
   robustness checks, a better figure or a cleaner identification. Ambition is welcome, but keep it honest.
3. Write, compile, and look at every page of the PDF. Render pages to PNG with PyMuPDF
   (`uv pip install pymupdf`) and view them with your file-reading tool. Fix layout problems: overfull boxes,
   floats far from their text, unreadable figures.
4. **An independent referee will review your PDF** against the code, data and references. You will then
   revise. Make the referee's job easy: `NOTES.md` should map every table and figure to the script that makes
   it.
5. Final reply: the PDF path, page count, a 10-line summary of the paper's findings, and a list of anything
   you could not verify or reproduce.
