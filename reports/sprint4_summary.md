# Sprint 4 summary

<!-- The remaining sections will be filled in at the end of Sprint 4. -->

## Known issues

### Mojibake in posting and statement text (deferred)
- 87 postings' `duties` and 12 rules-v2 statements contain mis-decoded characters, e.g.
  "organizationâs" for "organization's".
- **Cause:** the text was decoded with the wrong codec at USAJobs ingest
  (`src/ingest/load_usajobs.py`).
- **Status:** the data is left as is for now.
- **Fix:** repair the loader, then re-run extraction, embedding and every downstream step
  for the affected postings.
