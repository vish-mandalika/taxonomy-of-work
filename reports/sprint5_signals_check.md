# Sprint 5: task-skill signals (check)

- Hierarchy `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5`: 46 leaves x 35 O*NET skills = 1,610 rows. Model `sentence-transformers/all-MiniLM-L6-v2`.
- Skill texts: `<name>: <definition>` from `data/onet/Content Model Reference.xlsx` (all 35 found, names match).
- IM exclusion filter (recommend_suppress = 'Y' or not_relevant = 'Y') removed 0 rows; 910 occupations rated. Each skill is centred on its mean IM across them.
- Prior weight per statement w = max(0, cosine - 0.5). The gate uses the **rated** weight (occupations with IM ratings): prior is NULL below `prior_min_weight` = 0.5.
- `prior_min_weight` = 0.5 sits in the gap between leaf 000 (0.29) and leaf 015 (0.74), the two lowest total weights. The gate measures the **amount** of O*NET evidence (a sum, so it grows with leaf size); `mean_w_per_statement` is shown alongside as a measure of match **quality**.
- Leaf centroid: unit-length mean of all `hierarchy_leaf_membership` members (core, fallback, provisional). Cosine with the stored core-only `topics.centroid`: min 0.8983, median 0.9919.

## Signals

| signal | min | median | max | leaf_std_min | leaf_std_median | leaf_std_max | non_null_rows |
|---|---|---|---|---|---|---|---|
| semantic | -0.0231 | 0.2397 | 0.7202 | 0.0591 | 0.096 | 0.1796 | 1610 |
| prior | -1.0149 | 0.2231 | 1.5355 | 0.0904 | 0.337 | 0.4887 | 1575 |
| cooc | nan | nan | nan | nan | nan | nan | 0 |

Small semantic spread (leaf std across the 35 skills < half the median leaf std, 0.0480): none.

## Prior evidence weight per leaf

Leaves with NULL prior: 000 (rated 0.286). Gating on rated weight moved no leaf across the cut-off. Rated weight is the same for all 35 skills in every leaf (every rated occupation has all 35 IM ratings).

| leaf | name | statements | matches_above_min_sim | weight_total | weight_rated | rated_share | mean_w_per_statement | gate_total | gate_rated |
|---|---|---|---|---|---|---|---|---|---|
| 000 | Administer and review polygraph examinations | 15 | 8 | 0.286 | 0.286 | 1.0 | 0.0191 | False | False |
| 015 | Manage networking and communications portfolio programs | 13 | 11 | 0.741 | 0.741 | 1.0 | 0.057 | True | True |
| 002 | Provide medical oversight and liaison for detained non-citizens | 17 | 15 | 0.83 | 0.83 | 1.0 | 0.0488 | True | True |
| 016 | Interpret and advise on securities laws for investment entities | 12 | 11 | 1.309 | 0.981 | 0.75 | 0.1091 | True | True |
| 036 | Maintain liaison with external organizations | 14 | 14 | 1.46 | 1.46 | 1.0 | 0.1043 | True | True |
| 052 | Develop and manage comprehensive cybersecurity programs | 23 | 20 | 1.529 | 1.529 | 1.0 | 0.0665 | True | True |
| 055 | Configure, secure, and maintain server systems | 14 | 14 | 1.712 | 1.712 | 1.0 | 0.1223 | True | True |
| 004 | Provide and coordinate patient care | 36 | 35 | 2.295 | 2.295 | 1.0 | 0.0637 | True | True |
| 033 | Prepare and deliver survey reports and analyses | 15 | 15 | 2.31 | 2.31 | 1.0 | 0.154 | True | True |
| 053 | Provide technical support and customer service | 14 | 14 | 2.421 | 2.421 | 1.0 | 0.173 | True | True |
| 040 | Prepare and submit monthly reports | 16 | 16 | 2.602 | 2.602 | 1.0 | 0.1626 | True | True |
| 041 | Maintain and prepare reports and records | 17 | 17 | 2.682 | 2.682 | 1.0 | 0.1578 | True | True |
| 066 | Advise employees and managers on personnel matters | 17 | 17 | 2.95 | 2.95 | 1.0 | 0.1735 | True | True |
| 003 | Administer and manage anesthesia care | 14 | 14 | 3.288 | 3.288 | 1.0 | 0.2348 | True | True |
| 051 | Develop and coordinate IT policies and requirements | 35 | 33 | 3.515 | 3.515 | 1.0 | 0.1004 | True | True |
| 056 | Troubleshoot and resolve technical system problems | 26 | 25 | 3.536 | 3.536 | 1.0 | 0.136 | True | True |
| 006 | Assign work and train crew members | 20 | 20 | 3.77 | 3.77 | 1.0 | 0.1885 | True | True |
| 044 | Administer military personnel programs and advise commanders | 56 | 49 | 3.871 | 3.871 | 1.0 | 0.0691 | True | True |
| 069 | Develop and oversee procurement policies and processes | 35 | 32 | 3.878 | 3.828 | 0.987 | 0.1108 | True | True |
| 047 | Assess and maintain shipboard weapon and electronic systems | 55 | 43 | 3.917 | 3.917 | 1.0 | 0.0712 | True | True |
| 037 | Lead project planning and strategic initiatives | 38 | 37 | 3.929 | 3.831 | 0.975 | 0.1034 | True | True |
| 068 | Provide HR management and advisory services | 42 | 41 | 3.984 | 3.984 | 1.0 | 0.0948 | True | True |
| 021 | Participate in meetings, conferences, and projects | 29 | 27 | 4.143 | 4.143 | 1.0 | 0.1429 | True | True |
| 045 | Direct and evaluate the work of subordinates | 25 | 25 | 4.47 | 4.47 | 1.0 | 0.1788 | True | True |
| 014 | Maintain inventory of supplies and materials | 23 | 23 | 4.551 | 4.551 | 1.0 | 0.1979 | True | True |
| 031 | Provide legal research, advice and litigation support | 31 | 30 | 4.702 | 4.702 | 1.0 | 0.1517 | True | True |
| 043 | Supervise staff and oversee unit operations | 39 | 37 | 4.749 | 4.749 | 1.0 | 0.1218 | True | True |
| 072 | Manage position classification and personnel actions | 35 | 35 | 4.825 | 4.825 | 1.0 | 0.1379 | True | True |
| 059 | Analyze costs and prepare cost estimates | 28 | 28 | 4.86 | 4.86 | 1.0 | 0.1736 | True | True |
| 013 | Develop and implement treatment plans | 27 | 27 | 5.869 | 5.363 | 0.914 | 0.2174 | True | True |
| 058 | Review construction plans and ensure code compliance | 31 | 31 | 6.243 | 6.243 | 1.0 | 0.2014 | True | True |
| 008 | Share nursing knowledge to support safe patient care | 42 | 42 | 7.301 | 7.301 | 1.0 | 0.1738 | True | True |
| 049 | Perform other duties as assigned | 36 | 35 | 7.303 | 7.303 | 1.0 | 0.2029 | True | True |
| 010 | Provide physical therapy evaluation and treatment | 46 | 46 | 7.42 | 7.42 | 1.0 | 0.1613 | True | True |
| 060 | Analyze and improve program operations | 50 | 50 | 7.591 | 7.591 | 1.0 | 0.1518 | True | True |
| 011 | Document patient medical records and notes | 50 | 50 | 7.819 | 7.587 | 0.97 | 0.1564 | True | True |
| 032 | Conduct criminal investigations | 60 | 60 | 9.509 | 9.509 | 1.0 | 0.1585 | True | True |
| 057 | Plan and schedule work activities | 54 | 54 | 10.301 | 10.301 | 1.0 | 0.1908 | True | True |
| 061 | Develop and manage employee performance standards | 56 | 56 | 10.482 | 10.482 | 1.0 | 0.1872 | True | True |
| 042 | Develop, deliver, and evaluate training programs | 72 | 71 | 11.271 | 11.235 | 0.997 | 0.1565 | True | True |
| 019 | Plan, conduct, and improve audit programs | 85 | 85 | 12.068 | 12.068 | 1.0 | 0.142 | True | True |
| 034 | Interpret policies and evaluate compliance with regulations | 81 | 78 | 14.642 | 14.432 | 0.986 | 0.1808 | True | True |
| 018 | Investigate accidents and mishaps | 79 | 79 | 15.209 | 14.992 | 0.986 | 0.1925 | True | True |
| 020 | Maintain and analyze accounting records | 129 | 128 | 21.075 | 21.075 | 1.0 | 0.1634 | True | True |
| 001 | Coordinate food service operations and clinical nutrition programs | 176 | 176 | 31.882 | 31.429 | 0.986 | 0.1811 | True | True |
| 050 | Install, repair, and maintain electrical distribution systems | 206 | 198 | 33.149 | 32.049 | 0.967 | 0.1609 | True | True |

## Spearman: semantic vs prior

- Overall (pooled over 1575 non-NULL rows): 0.107. With semantic centred per leaf (removes between-leaf level differences): 0.117.
- Per leaf (35 skills each, 45 leaves): median 0.062, min -0.328, max 0.905, negative in 17.

| leaf | name | spearman |
|---|---|---|
| 034 | Interpret policies and evaluate compliance with regulations | -0.328 |
| 053 | Provide technical support and customer service | -0.309 |
| 040 | Prepare and submit monthly reports | -0.275 |
| 011 | Document patient medical records and notes | -0.266 |
| 002 | Provide medical oversight and liaison for detained non-citizens | -0.224 |
| 020 | Maintain and analyze accounting records | -0.217 |
| 019 | Plan, conduct, and improve audit programs | -0.201 |
| 032 | Conduct criminal investigations | -0.182 |
| 004 | Provide and coordinate patient care | -0.143 |
| 018 | Investigate accidents and mishaps | -0.115 |
| 033 | Prepare and deliver survey reports and analyses | -0.113 |
| 044 | Administer military personnel programs and advise commanders | -0.096 |
| 052 | Develop and manage comprehensive cybersecurity programs | -0.08 |
| 003 | Administer and manage anesthesia care | -0.057 |
| 041 | Maintain and prepare reports and records | -0.045 |
| 069 | Develop and oversee procurement policies and processes | -0.026 |
| 058 | Review construction plans and ensure code compliance | -0.007 |
| 036 | Maintain liaison with external organizations | 0.001 |
| 010 | Provide physical therapy evaluation and treatment | 0.027 |
| 043 | Supervise staff and oversee unit operations | 0.034 |
| 016 | Interpret and advise on securities laws for investment entities | 0.042 |
| 068 | Provide HR management and advisory services | 0.048 |
| 015 | Manage networking and communications portfolio programs | 0.062 |
| 055 | Configure, secure, and maintain server systems | 0.063 |
| 031 | Provide legal research, advice and litigation support | 0.099 |
| 061 | Develop and manage employee performance standards | 0.111 |
| 049 | Perform other duties as assigned | 0.112 |
| 072 | Manage position classification and personnel actions | 0.117 |
| 051 | Develop and coordinate IT policies and requirements | 0.152 |
| 066 | Advise employees and managers on personnel matters | 0.167 |
| 013 | Develop and implement treatment plans | 0.176 |
| 042 | Develop, deliver, and evaluate training programs | 0.201 |
| 060 | Analyze and improve program operations | 0.225 |
| 001 | Coordinate food service operations and clinical nutrition programs | 0.245 |
| 037 | Lead project planning and strategic initiatives | 0.248 |
| 057 | Plan and schedule work activities | 0.287 |
| 045 | Direct and evaluate the work of subordinates | 0.308 |
| 059 | Analyze costs and prepare cost estimates | 0.389 |
| 008 | Share nursing knowledge to support safe patient care | 0.417 |
| 021 | Participate in meetings, conferences, and projects | 0.464 |
| 056 | Troubleshoot and resolve technical system problems | 0.481 |
| 006 | Assign work and train crew members | 0.578 |
| 047 | Assess and maintain shipboard weapon and electronic systems | 0.742 |
| 014 | Maintain inventory of supplies and materials | 0.873 |
| 050 | Install, repair, and maintain electrical distribution systems | 0.905 |

## Top 5 skills by each signal

| leaf | name | top 5 by semantic | top 5 by prior |
|---|---|---|---|
| 050 | Install, repair, and maintain electrical distribution systems | Installation (0.639), Operations Monitoring (0.622), Equipment Maintenance (0.589), Equipment Selection (0.522), Repairing (0.516) | Repairing (1.212), Troubleshooting (1.115), Equipment Maintenance (1.114), Installation (1.043), Equipment Selection (0.829) |
| 020 | Maintain and analyze accounting records | Management of Financial Resources (0.614), Systems Analysis (0.400), Quality Control Analysis (0.397), Operations Analysis (0.397), Monitoring (0.377) | Management of Financial Resources (0.762), Mathematics (0.751), Reading Comprehension (0.282), Writing (0.235), Complex Problem Solving (0.221) |
| 042 | Develop, deliver, and evaluate training programs | Instructing (0.618), Learning Strategies (0.597), Management of Personnel Resources (0.552), Equipment Selection (0.408), Active Learning (0.405) | Learning Strategies (0.815), Instructing (0.802), Writing (0.588), Operations Analysis (0.554), Systems Evaluation (0.551) |
| 011 | Document patient medical records and notes | Monitoring (0.373), Operations Monitoring (0.327), Systems Evaluation (0.311), Equipment Maintenance (0.308), Systems Analysis (0.278) | Social Perceptiveness (0.965), Service Orientation (0.931), Persuasion (0.784), Active Learning (0.712), Monitoring (0.677) |
| 069 | Develop and oversee procurement policies and processes | Equipment Selection (0.457), Management of Material Resources (0.443), Operations Analysis (0.419), Management of Personnel Resources (0.412), Management of Financial Resources (0.383) | Management of Financial Resources (1.028), Management of Material Resources (0.745), Negotiation (0.727), Management of Personnel Resources (0.602), Persuasion (0.464) |

## Leaf centroid vs stored topics.centroid

| leaf | cosine_with_stored_centroid |
|---|---|
| 011 | 0.8983 |
| 061 | 0.9096 |
| 037 | 0.9383 |
| 018 | 0.9611 |
| 004 | 0.9676 |
| 049 | 0.97 |
| 001 | 0.9703 |
| 008 | 0.9727 |
| 014 | 0.9781 |
| 058 | 0.9795 |
| 069 | 0.9825 |
| 036 | 0.9827 |
| 045 | 0.9827 |
| 053 | 0.9828 |
| 033 | 0.9839 |
| 059 | 0.9847 |
| 034 | 0.9867 |
| 040 | 0.9868 |
| 047 | 0.9871 |
| 043 | 0.9878 |
| 041 | 0.9894 |
| 013 | 0.9907 |
| 066 | 0.9914 |
| 006 | 0.9923 |
| 044 | 0.9923 |
| 060 | 0.9933 |
| 021 | 0.9946 |
| 057 | 0.9948 |
| 072 | 0.9954 |
| 032 | 0.9955 |
| 051 | 0.9967 |
| 003 | 0.9967 |
| 042 | 0.9973 |
| 010 | 0.9973 |
| 052 | 0.9975 |
| 055 | 0.9976 |
| 068 | 0.9977 |
| 050 | 0.9991 |
| 031 | 0.9994 |
| 019 | 0.9995 |
| 000 | 1.0 |
| 015 | 1.0 |
| 016 | 1.0 |
| 002 | 1.0 |
| 020 | 1.0 |
| 056 | 1.0 |
