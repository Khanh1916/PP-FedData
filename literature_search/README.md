# Literature search

The three searches behind the study's statements about prior work, each with its own question:

- **A:** federated generative models for intrusion detection, the privacy protection they apply and what they measure on
  minority classes;
- **B:** marginal-based differentially private synthesis on federated or distributed data, and the data it was evaluated on;
- **C:** published studies that train or test a detector on the DoS/DDoS-MQTT-IoT dataset (the works citing the dataset
  paper).

All three follow one protocol, written before any record was screened. The searches ran on 2026-12-10 and 2026-12-11, screening and full-text reading
followed on 2026-12-11, and the full texts obtained later by the team were read on 2026-12-12. One reviewer screened and extracted every record.

`flow_counts.md` gives the count at every stage, with the records whose full text could not be read; `protocol.md` logs the sources that could not be
searched.

| File | What it holds |
|---|---|
| `protocol.md` | questions, sources, search strings, criteria and procedure; every change after the start, with its date and reason |
| `flow_counts.md` | counts at every stage of each search, the studies read in full and the records left unresolved |
| `A_openalex.json`, `A_arxiv.json`, `A_arxiv_FI.json`, `A_springer.json` | records of search A per source, with the query and the run |
| `A_abstracts_filled.json` | abstracts looked up by DOI for records of A that had none (Semantic Scholar, Crossref) |
| `A_screen_ta_1.txt` to `A_screen_ta_4.txt` | title and abstract decisions of A001-A358, one code and one reason per record |
| `A_screen_ta_chk.txt` | second look at the records of A coded `chk` that have an abstract |
| `A_screen_ta_final.json` | final title and abstract decision of A001-A358 (id, title, DOI, decision, reason) |
| `A_screen_ta_ieee.json` | title and abstract decisions of the 466 records that only IEEE Xplore found (A359-A824) |
| `A_extraction.csv` | full-text stage and extraction of search A (generator, where it is trained, DP, cryptography, minority classes, MQTT) |
| `B_openalex.json`, `B_arxiv.json`, `B_arxiv_PS.json` | records of search B per source |
| `B_merged.json` | search B after removing duplicates |
| `B_screen_ta.txt` | title and abstract decisions of search B |
| `B_extraction.csv` | full-text stage and extraction of search B (generator, partition, protection, datasets) |
| `C_openalex.json` | works citing the dataset paper in OpenAlex |
| `C_merged.json` | search C after removing duplicates |
| `C_screen_ta.txt` | title and abstract decisions of search C |
| `C_fulltext.csv` | full-text stage of search C: whether each work trains or tests a detector on the dataset, with a note |
| `scripts/` | the scripts that fetched, merged, screened and extracted the records ([scripts/README.md](scripts/README.md)) |
| `.gitignore` | keeps the IEEE Xplore files below out of the repository |

Not committed: `ieee_ris/` (the six IEEE Xplore RIS exports), `A_ieee.json` (the same records as JSON) and
`A_merged.json` (search A after removing duplicates). They hold IEEE abstracts, which IEEE terms do not allow
redistributing, so they stay on the team machine. The screening files and `A_extraction.csv` keep the id, title, DOI
and decision of every record of search A.

Two scripts write the extraction tables and print the counts of `flow_counts.md`. Run them from this folder:
`python -I scripts/bc_extract.py` (searches B and C) and `python -I scripts/a_extract.py` (search A, needs
`A_merged.json`).
