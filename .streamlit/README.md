# <img src="../docs/logo.svg" width="30" alt="" align="center"> `.streamlit/` — settings of the Streamlit demo

| File | Role |
|---|---|
| `config.toml` | `gatherUsageStats = false`: Streamlit sends no usage statistics while the demo runs (the project is about privacy). `[theme]`: the look of the interactive page (`docs/index.html`), light or dark after the reader's system |
| `page_1_data.png`, `page_3_recommendation.png`, `page_4_samples_dark.png` | the pictures below, taken from the running demo on 2026-12-22; they do not follow later runs |

Streamlit reads this folder from the **current working directory**. `python -m ppfeddata.cli demo` starts Streamlit in the root of the
repository and also passes `--browser.gatherUsageStats false` on the command line, which wins over any config file or environment
variable; so the demo sends nothing from whatever folder the command is typed in. If you start it yourself with
`streamlit run demo/app.py`, do it from the root of the repository, or this file is not read. The demo itself:
[demo/README.md](../demo/README.md).

Colours, square corners and fonts come from `config.toml`; the band at the top, the list of pages and a few details, for which Streamlit has no option,
come from [demo/style.css](../demo/style.css) (SPEC_DEVIATIONS C.20).

The demo needs no secrets, so there is no `secrets.toml`; if one is ever added, it must not be committed.

## What the demo looks like

**Page 1, Data:** how many packets of each class are in the train, validation and test sets.

![Page 1 of the demo: the number of rows per split and per class](page_1_data.png)

**Page 3, Trade-offs and recommendation:** choose who is trusted, the largest ε and the priority, and read which configuration fits. Here the example `cloud-aggregator`:
the gateways of one company, a server that is not trusted, ε at most 5.

![Page 3 of the demo: the requirement cloud-aggregator and the configuration recommended for it](page_3_recommendation.png)

**Page 4, Generate samples (dark mode):** synthetic packets drawn from a generator trained in the study, with a button to download them as CSV.

![Page 4 of the demo in dark mode: a table of synthetic packets](page_4_samples_dark.png)
