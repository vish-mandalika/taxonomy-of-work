# Sprint 4 runbook: topic names, agency stoplist, evaluation workbook

Needs `data/taxonomy.duckdb` **after** the seed-stability refit and noise fallback (PRs #7 and
#8), i.e. with the `persistent_topics` and `persistent_membership` views, plus a `.env` with
`GROQ_API_KEY`. LLM calls are cached, and only step 3 writes to the database.

## What gets named
The 43 persistent topics of `topics.labels.run` (`rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10`),
read from `persistent_topics`. Examples come from their **core** members in
`persistent_membership`, the statements closest to the stored centroid plus 4 random ones.
Fallback members are counted in the CSV but not shown to the LLM.

## Agency stoplist
One list: `topics.agency_stoplist.terms` in `config.yaml`. The naming step always applies it:
- **Keywords:** c-TF-IDF keywords exclude it (`ctfidf_keywords(exclude=...)`, same as
  `src.topics.seed_stability`).
- **Statements shown to the LLM:** agency names are replaced by `[agency]`. This uses the
  stoplist plus the built-in acronym and phrase lists in `src/topics/agency.py` (VA, DoD, ICE,
  Navy, soldiers ...). `reserve` is excluded from masking because it is also an ordinary word.

Add a term to the config list if it should also be dropped from the keywords in the CSV.

## 1. Draft names (43 LLM calls)
```powershell
python -m src.topics.label_topics
```
Writes `reports/sprint4_topic_labels.csv`: per topic, size, core/fallback counts,
persistence, Sprint 3 keywords, stoplisted keywords, 5 example statements, and the LLM's name,
description, quality flag (clean / mixed / vague), the activities if mixed, and its reason.

## 2. Human check
Open the CSV in Excel and, for every topic:
- `human_verdict`: clean / mixed / vague (your call);
- `human_name` / `human_description`: only where the LLM's is wrong;
- `human_note`: anything worth recording.

Pay attention to rows with `name_mentions_agency = True` or a high `agency_share`. Re-running
step 1 keeps the `human_*` columns.

## 3. Write names into the database
```powershell
python -m src.topics.label_topics --apply
```
Refuses while any `human_verdict` is empty, or if the CSV's topics don't match
`persistent_topics`. Sets `topics.name` / `topics.description`, so `persistent_topics` shows
them. Non-persistent topics keep their keyword names.

## 4. Evaluation workbook
```powershell
python -m src.report.build_eval_xlsx
```
Builds `reports/evaluation.xlsx`. Sheets without a source yet are listed as pending on the
Summary sheet.
