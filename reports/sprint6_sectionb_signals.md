# Sprint 6 step 3: Section B skill topics per task (signals)

- Hierarchy `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5`; 46 tasks x 87 Section B skill topics (branch = skill; 8 requirement and 3 generic topics left out), dense.
- Topic text `name: description`, embedded with `sentence-transformers/all-MiniLM-L6-v2`; leaf centroids as `src.mapping.signals`.
- Statuses kept as columns, not filtered: keep 58, low_specificity 22, mixed_unresolved 7.

## Gate: Abhi's `demo/data/task_sectionb_map.csv` reproduced

Three conditions, all met (**gate passed**) on his 368 rows:
1. **Exact float32 replica** of his computation (`mt.load_taxonomy` centroids, `mt.embed`): equal at 4 decimals 368/368 (semantic) and 368/368 (semantic_centred).
2. **Ours, float64** (centroids as `src.mapping.signals`): max |diff| semantic 5.3e-05, semantic_centred 5.5e-05 (limit 1e-4).
3. **Variant A's top 5 per task equals his ranks 1-5** for all 46 tasks.

The first gate (amended after it failed) also required float64 with taxonomy.json's centroids to match exactly; it gave 365/368 and 365/368. The rows it missed all sit on a 4th-decimal rounding boundary, where float32 (his) and float64 (ours) round to neighbouring values; for example task 068 x topic 82: float64 0.534549 rounds to 0.5345, his float32 value to 0.5346. Same method and inputs; everything else here stays float64.

| column | task | topic | float64 | abhi |
|---|---|---|---|---|
| semantic | 068 | 82 | 0.534549 | 0.5346 |
| semantic | 045 | 65 | 0.476852 | 0.4768 |
| semantic | 058 | 110 | 0.35015 | 0.3501 |
| semantic_centred | 011 | 13 | 0.11405 | 0.1141 |
| semantic_centred | 051 | 66 | 0.322951 | 0.3229 |
| semantic_centred | 000 | 99 | 0.03605 | 0.036 |

## Transferred prior: weight concentration and overlap with A

- **Variant B was changed on this diagnostic, before any judging.** The plan's weights (every skill with a positive sim) were almost uniform, so B now uses each topic's **top 3 O*NET skills** by sim (positive sims only), renormalised. The other two rows are diagnostics only and are not judged.
- prior_sb is NULL for leaf 000 (its O*NET prior is NULL); B falls back to A there.

| weights | top-1 share (min / median / max) | skills with weight (min / median / max) | topics with no weight | top-5 overlap with A | union pairs (top 5) |
|---|---|---|---|---|---|
| top-3 (judged B) | 0.335 / 0.374 / 0.550 | 3 / 3 / 3 | 0 | 60% | 323 |
| all positive (diagnostic) | 0.045 / 0.064 / 0.137 | 27 / 35 / 35 | 0 | 61% | 319 |
| centred: max(0, sim - topic mean) (diagnostic) | 0.109 / 0.174 / 0.379 | 12 / 16 / 21 | 0 | 54% | 336 |

## Judged B: each topic's top-3 O*NET skills (weight shares)

| topic | name | status | skills (share) |
|---|---|---|---|
| 0 | Regulatory Compliance & Standards | keep | Quality Control Analysis 0.40, Systems Analysis 0.31, Monitoring 0.29 |
| 1 | Banking Products & Lending | keep | Operations Analysis 0.37, Learning Strategies 0.34, Installation 0.29 |
| 2 | Communication & Interpersonal Skills | keep | Speaking 0.36, Social Perceptiveness 0.32, Writing 0.32 |
| 4 | General Data Handling & Analysis | low_specificity | Quality Control Analysis 0.34, Monitoring 0.33, Systems Analysis 0.33 |
| 5 | Agile & Software Development Practices | keep | Learning Strategies 0.38, Complex Problem Solving 0.33, Programming 0.29 |
| 6 | Employment, Jobs & Labor Law Terms | low_specificity | Reading Comprehension 0.36, Management of Personnel Resources 0.35, Programming 0.29 |
| 8 | Initiative, Judgment & Decision-Making | low_specificity | Judgment and Decision Making 0.38, Complex Problem Solving 0.32, Coordination 0.30 |
| 9 | Workplace Safety & Hazard Protection | keep | Equipment Maintenance 0.38, Operations Monitoring 0.31, Management of Personnel Resources 0.31 |
| 12 | Microsoft Office Suite Proficiency | keep | Reading Comprehension 0.38, Programming 0.33, Equipment Selection 0.29 |
| 13 | Healthcare Settings & Patient Care | low_specificity | Systems Analysis 0.36, Service Orientation 0.35, Operation and Control 0.29 |
| 14 | Teamwork & Cross-Functional Collaboration | keep | Coordination 0.38, Negotiation 0.33, Complex Problem Solving 0.29 |
| 15 | Marketing, Branding & Digital Advertising | keep | Persuasion 0.39, Operations Analysis 0.32, Science 0.29 |
| 17 | Facilities & Property Management | keep | Management of Material Resources 0.42, Operation and Control 0.30, Equipment Maintenance 0.28 |
| 20 | Operations Management & Excellence | low_specificity | Operation and Control 0.38, Management of Personnel Resources 0.32, Equipment Maintenance 0.31 |
| 23 | Solution Design & Architecture | low_specificity | Complex Problem Solving 0.34, Operations Analysis 0.34, Technology Design 0.33 |
| 25 | Relationship Building & Management | keep | Negotiation 0.40, Management of Personnel Resources 0.31, Operations Analysis 0.29 |
| 26 | Organizational & Time Management Skills | keep | Time Management 0.42, Management of Personnel Resources 0.33, Management of Material Resources 0.25 |
| 28 | Sales & Consultative Selling | keep | Negotiation 0.35, Operations Analysis 0.33, Speaking 0.31 |
| 29 | Business Process & Procedure Management | low_specificity | Quality Control Analysis 0.34, Operations Analysis 0.34, Management of Personnel Resources 0.32 |
| 30 | Human Resources & Talent Acquisition | keep | Management of Personnel Resources 0.48, Management of Material Resources 0.28, Management of Financial Resources 0.24 |
| 31 | Research Methods & Subject Expertise | low_specificity | Complex Problem Solving 0.34, Science 0.34, Learning Strategies 0.32 |
| 32 | Explaining Complex Ideas to Diverse Audiences | keep | Writing 0.34, Speaking 0.33, Complex Problem Solving 0.33 |
| 34 | Industry Domain Knowledge | low_specificity | Equipment Selection 0.34, Operations Analysis 0.33, Systems Analysis 0.33 |
| 35 | Databases, SQL & Data Warehousing | keep | Programming 0.36, Operations Analysis 0.33, Operations Monitoring 0.31 |
| 37 | Accounting, Finance & Budgeting | keep | Management of Financial Resources 0.45, Management of Personnel Resources 0.29, Learning Strategies 0.26 |
| 39 | Customer & Client Service | keep | Service Orientation 0.40, Equipment Maintenance 0.32, Quality Control Analysis 0.28 |
| 40 | Employee Training & Development | low_specificity | Management of Personnel Resources 0.43, Learning Strategies 0.32, Instructing 0.26 |
| 41 | Language Proficiency & Bilingualism | keep | Reading Comprehension 0.40, Writing 0.31, Learning Strategies 0.28 |
| 44 | Statistical & Econometric Analysis | keep | Systems Analysis 0.40, Quality Control Analysis 0.30, Monitoring 0.30 |
| 47 | Legal Practice & Litigation | keep | Learning Strategies 0.37, Complex Problem Solving 0.32, Quality Control Analysis 0.31 |
| 48 | Fast-Paced & Independent Work | low_specificity | Time Management 0.36, Coordination 0.32, Instructing 0.32 |
| 50 | Prioritization & Deadline Management | keep | Time Management 0.40, Management of Personnel Resources 0.31, Coordination 0.29 |
| 51 | Graphic Design & Creative Software | keep | Programming 0.46, Technology Design 0.27, Instructing 0.26 |
| 52 | UX/UI Design & Usability | keep | Technology Design 0.37, Operations Analysis 0.35, Systems Analysis 0.28 |
| 53 | Team Leadership & Motivation | keep | Management of Personnel Resources 0.41, Instructing 0.30, Monitoring 0.29 |
| 54 | Sales & Business Operations | low_specificity | Operation and Control 0.36, Operations Analysis 0.35, Equipment Maintenance 0.29 |
| 55 | Problem Identification & Resolution | low_specificity | Complex Problem Solving 0.35, Troubleshooting 0.35, Operations Analysis 0.29 |
| 57 | Data Analysis & Actionable Insights | keep | Systems Analysis 0.37, Monitoring 0.34, Active Learning 0.30 |
| 58 | Laboratory Operations & Equipment | keep | Equipment Selection 0.35, Operation and Control 0.34, Operations Monitoring 0.30 |
| 59 | Machine Learning & Predictive Modeling | keep | Programming 0.35, Active Learning 0.33, Operations Monitoring 0.32 |
| 60 | Inventory, Warehouse & Supply Chain Management | keep | Management of Material Resources 0.40, Operation and Control 0.32, Equipment Maintenance 0.29 |
| 62 | Basic Computer & Office Equipment Use | keep | Equipment Selection 0.38, Operations Monitoring 0.32, Technology Design 0.30 |
| 63 | Creative & Strategic Thinking | keep | Critical Thinking 0.42, Complex Problem Solving 0.31, Learning Strategies 0.28 |
| 64 | Multitasking & Workload Prioritization | keep | Time Management 0.36, Coordination 0.33, Management of Material Resources 0.32 |
| 65 | Leadership & People Management | low_specificity | Management of Personnel Resources 0.45, Time Management 0.30, Management of Material Resources 0.25 |
| 66 | Management Systems & IT Administration | low_specificity | Systems Analysis 0.34, Operation and Control 0.34, Management of Personnel Resources 0.33 |
| 68 | Event & Meeting Planning | low_specificity | Complex Problem Solving 0.36, Learning Strategies 0.32, Coordination 0.32 |
| 69 | Polymer & Analytical Chemistry | keep | Management of Material Resources 0.37, Complex Problem Solving 0.33, Quality Control Analysis 0.30 |
| 70 | CRM, ERP & SaaS Business Software | keep | Operations Analysis 0.37, Management of Personnel Resources 0.32, Systems Analysis 0.32 |
| 71 | Professional Conduct & Confidentiality | keep | Speaking 0.35, Management of Personnel Resources 0.33, Instructing 0.32 |
| 72 | Physical Lifting & Manual Handling | keep | Equipment Selection 0.38, Management of Material Resources 0.32, Equipment Maintenance 0.30 |
| 73 | Manufacturing Operations & Production | keep | Operation and Control 0.37, Operations Analysis 0.32, Equipment Selection 0.31 |
| 74 | Problem Solving & Troubleshooting | keep | Complex Problem Solving 0.38, Troubleshooting 0.34, Systems Analysis 0.28 |
| 75 | Construction Methods & Management | keep | Management of Material Resources 0.38, Learning Strategies 0.33, Equipment Maintenance 0.29 |
| 78 | Government & Public Sector Experience | keep | Service Orientation 0.40, Systems Analysis 0.31, Systems Evaluation 0.29 |
| 79 | Project & Product Management | keep | Management of Material Resources 0.36, Operations Analysis 0.35, Time Management 0.29 |
| 80 | Pharmaceutical & Biotech Domain Knowledge | keep | Science 0.35, Active Learning 0.33, Learning Strategies 0.32 |
| 81 | Customer Experience Delivery | keep | Service Orientation 0.35, Technology Design 0.34, Operations Analysis 0.31 |
| 82 | People & Team Supervision | low_specificity | Management of Personnel Resources 0.44, Time Management 0.29, Monitoring 0.27 |
| 83 | K-12 School Education & Administration | keep | Learning Strategies 0.41, Mathematics 0.31, Active Learning 0.28 |
| 84 | Email & Messaging Tools | keep | Technology Design 0.35, Operations Analysis 0.33, Programming 0.31 |
| 85 | Contract Negotiation & Administration | keep | Negotiation 0.45, Equipment Selection 0.28, Management of Personnel Resources 0.27 |
| 86 | Teaching & Instructional Design | keep | Learning Strategies 0.43, Instructing 0.33, Complex Problem Solving 0.24 |
| 87 | Business Strategy & Development | low_specificity | Learning Strategies 0.41, Complex Problem Solving 0.30, Management of Personnel Resources 0.29 |
| 88 | Cloud Platforms & Microservices | keep | Service Orientation 0.38, Management of Material Resources 0.31, Systems Analysis 0.31 |
| 90 | Electronics & Instrumentation Hardware | low_specificity | Operations Monitoring 0.36, Equipment Selection 0.32, Installation 0.32 |
| 91 | AI, Generative AI & NLP | keep | Complex Problem Solving 0.36, Active Learning 0.33, Programming 0.31 |
| 92 | Self-Motivation & Learning Mindset | keep | Persuasion 0.34, Social Perceptiveness 0.33, Learning Strategies 0.33 |
| 93 | Performance Management & Metrics | low_specificity | Systems Evaluation 0.36, Monitoring 0.34, Management of Personnel Resources 0.30 |
| 96 | Culinary & Food Service Operations | keep | Operation and Control 0.34, Service Orientation 0.33, Equipment Selection 0.33 |
| 97 | Electrical Power Systems & Equipment | keep | Installation 0.35, Equipment Maintenance 0.33, Equipment Selection 0.32 |
| 98 | Written Communication & Documentation | keep | Writing 0.41, Programming 0.31, Reading Comprehension 0.29 |
| 99 | Environmental Science & Regulatory Compliance | keep | Science 0.45, Systems Analysis 0.30, Quality Control Analysis 0.26 |
| 101 | Insurance, Risk & Asset Finance | mixed_unresolved | Management of Financial Resources 0.49, Systems Analysis 0.28, Learning Strategies 0.24 |
| 103 | Vehicle Operation & Transportation | mixed_unresolved | Operation and Control 0.35, Operations Analysis 0.32, Equipment Maintenance 0.32 |
| 104 | Vehicle & Material Handling Equipment Operation | mixed_unresolved | Equipment Selection 0.35, Management of Material Resources 0.34, Equipment Maintenance 0.31 |
| 105 | Design (Software, Visual & General) | mixed_unresolved | Technology Design 0.38, Programming 0.33, Operations Analysis 0.29 |
| 107 | Community Outreach & Social Advocacy | mixed_unresolved | Service Orientation 0.41, Persuasion 0.34, Social Perceptiveness 0.26 |
| 109 | Adaptability to Change & Ambiguity | mixed_unresolved | Coordination 0.39, Systems Analysis 0.33, Technology Design 0.28 |
| 110 | Working in Variable Weather & Temperatures | keep | Systems Analysis 0.34, Equipment Selection 0.34, Management of Material Resources 0.32 |
| 111 | Working Under Pressure & Difficult Situations | low_specificity | Management of Personnel Resources 0.37, Time Management 0.32, Troubleshooting 0.31 |
| 112 | Programming & Scripting Languages | keep | Programming 0.55, Repairing 0.24, Installation 0.21 |
| 114 | Web Front-End & Java Technologies | mixed_unresolved | Programming 0.36, Technology Design 0.35, Systems Analysis 0.28 |
| 115 | Product Portfolio & Pricing | low_specificity | Operations Analysis 0.40, Management of Financial Resources 0.32, Management of Material Resources 0.28 |
| 117 | Retail Store Operations & Merchandising | keep | Operations Analysis 0.35, Equipment Selection 0.33, Equipment Maintenance 0.32 |
| 118 | Social Media Management Tools | keep | Monitoring 0.36, Instructing 0.32, Equipment Selection 0.32 |
| 119 | Google Workspace & Productivity Tools | keep | Operations Monitoring 0.34, Equipment Selection 0.34, Equipment Maintenance 0.32 |

## Example tasks

| task | A top 5 | B top 5 |
|---|---|---|
| 050 | Electrical Power Systems & Equipment; Electronics & Instrumentation Hardware; Basic Computer & Office Equipment Use; Vehicle & Material Handling Equipment Operation; Laboratory Operations & Equipment | Electrical Power Systems & Equipment; Electronics & Instrumentation Hardware; Laboratory Operations & Equipment; Vehicle & Material Handling Equipment Operation; Basic Computer & Office Equipment Use |
| 020 | Accounting, Finance & Budgeting; Insurance, Risk & Asset Finance; Banking Products & Lending; CRM, ERP & SaaS Business Software; Sales & Business Operations | Insurance, Risk & Asset Finance; Accounting, Finance & Budgeting; Product Portfolio & Pricing; Written Communication & Documentation; Performance Management & Metrics |
| 042 | Employee Training & Development; Teaching & Instructional Design; Self-Motivation & Learning Mindset; Fast-Paced & Independent Work; K-12 School Education & Administration | Employee Training & Development; Teaching & Instructional Design; Self-Motivation & Learning Mindset; Language Proficiency & Bilingualism; K-12 School Education & Administration |
| 011 | General Data Handling & Analysis; Healthcare Settings & Patient Care; Written Communication & Documentation; Microsoft Office Suite Proficiency; Pharmaceutical & Biotech Domain Knowledge | Pharmaceutical & Biotech Domain Knowledge; Written Communication & Documentation; Healthcare Settings & Patient Care; AI, Generative AI & NLP; Language Proficiency & Bilingualism |
| 069 | Contract Negotiation & Administration; Sales & Consultative Selling; Sales & Business Operations; Product Portfolio & Pricing; Business Strategy & Development | Product Portfolio & Pricing; Relationship Building & Management; Sales & Consultative Selling; Human Resources & Talent Acquisition; Accounting, Finance & Budgeting |
