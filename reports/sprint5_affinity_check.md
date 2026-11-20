# Sprint 5: task-skill affinity (check)

- Hierarchy `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5`. `weights_version`: `untuned-v0|semantic=0.5,prior=0.5,cooc=0|center=per_skill|normalize=global` (**untuned, provisional**).
- Semantic is centred per skill (minus its mean over the leaves) before normalising.
- `global`: each signal is percentile-ranked across all its non-NULL rows (all leaves x 35 skills, ties averaged). `per_leaf`: min-max within each leaf across its 35 skills. Weights, renormalisation and evidence are otherwise the same.
- **Written (CSV + DB): `normalize: global`.** The other column is the ablation, computed in the same run.
- Leaves scored without a signal (weights renormalised): 000. cooc is NULL everywhere with weight 0, so it never triggers renormalisation.

## Asserts (`normalize: global`)

| assert | pass | detail |
|---|---|---|
| exactly 46 x 35 rows | True | 1,610 rows |
| unique (task_id, skill) | True |  |
| task_id: 3 characters, a current leaf id | True | 46 distinct |
| skill exactly in ONET_SKILLS | True | 35 distinct |
| score numeric and finite | True | range 0.0012 to 0.9962 |

## Leaves 050, 020, 042, 011, 069, 000: top 5 by score

| task_id | name | score (global) | score (per_leaf) |
|---|---|---|---|
| 050 | Install, repair, and maintain electrical distribution systems | Installation (0.996), Equipment Maintenance (0.994), Repairing (0.992), Troubleshooting (0.979), Equipment Selection (0.977) | Installation (0.945), Equipment Maintenance (0.881), Repairing (0.871), Troubleshooting (0.777), Operations Monitoring (0.768) |
| 020 | Maintain and analyze accounting records | Management of Financial Resources (0.980), Mathematics (0.825), Reading Comprehension (0.664), Complex Problem Solving (0.571), Programming (0.547) | Management of Financial Resources (1.000), Mathematics (0.670), Reading Comprehension (0.550), Complex Problem Solving (0.501), Programming (0.493) |
| 042 | Develop, deliver, and evaluate training programs | Learning Strategies (0.986), Instructing (0.984), Active Learning (0.929), Management of Personnel Resources (0.923), Writing (0.866) | Instructing (0.996), Learning Strategies (0.991), Active Learning (0.741), Management of Personnel Resources (0.714), Writing (0.604) |
| 011 | Document patient medical records and notes | Writing (0.866), Active Listening (0.830), Monitoring (0.794), Speaking (0.792), Reading Comprehension (0.757) | Writing (0.891), Active Listening (0.841), Monitoring (0.805), Social Perceptiveness (0.802), Speaking (0.796) |
| 069 | Develop and oversee procurement policies and processes | Negotiation (0.959), Management of Financial Resources (0.939), Management of Material Resources (0.937), Management of Personnel Resources (0.825), Judgment and Decision Making (0.777) | Negotiation (0.919), Management of Financial Resources (0.880), Management of Material Resources (0.831), Judgment and Decision Making (0.700), Management of Personnel Resources (0.686) |
| 000 | Administer and review polygraph examinations | Active Listening (0.354), Monitoring (0.347), Persuasion (0.308), Reading Comprehension (0.299), Science (0.296) | Active Listening (1.000), Monitoring (0.987), Persuasion (0.945), Reading Comprehension (0.932), Science (0.926) |

Signals for the same leaves (the normalisation only rescales them):

| task_id | raw semantic | centred semantic | prior |
|---|---|---|---|
| 050 | Installation (0.639), Operations Monitoring (0.622), Equipment Maintenance (0.589), Equipment Selection (0.522), Repairing (0.516) | Installation (0.361), Operations Monitoring (0.289), Equipment Maintenance (0.273), Repairing (0.232), Equipment Selection (0.206) | Repairing (1.212), Troubleshooting (1.115), Equipment Maintenance (1.114), Installation (1.043), Equipment Selection (0.829) |
| 020 | Management of Financial Resources (0.614), Systems Analysis (0.400), Quality Control Analysis (0.397), Operations Analysis (0.397), Monitoring (0.377) | Management of Financial Resources (0.330), Quality Control Analysis (0.064), Programming (0.056), Troubleshooting (0.055), Reading Comprehension (0.053) | Management of Financial Resources (0.762), Mathematics (0.751), Reading Comprehension (0.282), Writing (0.235), Complex Problem Solving (0.221) |
| 042 | Instructing (0.618), Learning Strategies (0.597), Management of Personnel Resources (0.552), Equipment Selection (0.408), Active Learning (0.405) | Instructing (0.356), Learning Strategies (0.348), Active Learning (0.213), Management of Personnel Resources (0.192), Programming (0.124) | Learning Strategies (0.815), Instructing (0.802), Writing (0.588), Operations Analysis (0.554), Systems Evaluation (0.551) |
| 011 | Monitoring (0.373), Operations Monitoring (0.327), Systems Evaluation (0.311), Equipment Maintenance (0.308), Systems Analysis (0.278) | Writing (0.076), Active Listening (0.061), Speaking (0.043), Monitoring (0.024), Reading Comprehension (0.022) | Social Perceptiveness (0.965), Service Orientation (0.931), Persuasion (0.784), Active Learning (0.712), Monitoring (0.677) |
| 069 | Equipment Selection (0.457), Management of Material Resources (0.443), Operations Analysis (0.419), Management of Personnel Resources (0.412), Management of Financial Resources (0.383) | Negotiation (0.172), Equipment Selection (0.141), Management of Material Resources (0.116), Judgment and Decision Making (0.103), Management of Financial Resources (0.099) | Management of Financial Resources (1.028), Management of Material Resources (0.745), Negotiation (0.727), Management of Personnel Resources (0.602), Persuasion (0.464) |
| 000 | Monitoring (0.311), Quality Control Analysis (0.251), Operations Monitoring (0.244), Equipment Selection (0.219), Troubleshooting (0.205) | Active Listening (-0.035), Monitoring (-0.038), Persuasion (-0.046), Reading Comprehension (-0.049), Science (-0.050) | NULL |

## Each leaf's max score

Distribution over the 46 leaves (leaf in parentheses).

| normalize | min | median | max | leaf 000 max |
|---|---|---|---|---|
| global | 0.354 (000) | 0.934 | 0.996 (050) | 0.354 (Active Listening) |
| per_leaf | 0.770 (003) | 0.938 | 1.000 (000) | 1.000 (Active Listening) |

Lowest 8 leaves by max score under `global`:

| task_id | name | global | per_leaf |
|---|---|---|---|
| 000 | Administer and review polygraph examinations | 0.354 | 1.0 |
| 018 | Investigate accidents and mishaps | 0.675 | 0.786 |
| 040 | Prepare and submit monthly reports | 0.694 | 0.853 |
| 032 | Conduct criminal investigations | 0.773 | 0.909 |
| 002 | Provide medical oversight and liaison for detained non-citizens | 0.799 | 0.929 |
| 049 | Perform other duties as assigned | 0.828 | 0.881 |
| 003 | Administer and manage anesthesia care | 0.838 | 0.77 |
| 001 | Coordinate food service operations and clinical nutrition programs | 0.846 | 0.929 |

## Programming in 020 and 042

| task_id | normalize | Programming rank | score | in top 5 |
|---|---|---|---|---|
| 020 | global | 5 | 0.547 | yes |
| 020 | per_leaf | 5 | 0.493 | yes |
| 042 | global | 18 | 0.668 | no |
| 042 | per_leaf | 12 | 0.516 | no |

## Hub skills: leaves with the skill in their top 5

Across 46 leaves (each leaf contributes 5). Sorted by `score (global)`.

| skill | raw semantic | centred semantic | score (global) | score (per_leaf) | global - per_leaf |
|---|---|---|---|---|---|
| Management of Personnel Resources | 19 | 10 | 13 | 12 | 1 |
| Service Orientation | 13 | 11 | 13 | 11 | 2 |
| Systems Analysis | 16 | 7 | 12 | 10 | 2 |
| Management of Financial Resources | 8 | 8 | 12 | 14 | -2 |
| Systems Evaluation | 6 | 4 | 12 | 14 | -2 |
| Writing | 2 | 11 | 12 | 12 | 0 |
| Persuasion | 0 | 9 | 12 | 13 | -1 |
| Programming | 1 | 3 | 9 | 8 | 1 |
| Operations Analysis | 19 | 9 | 8 | 8 | 0 |
| Coordination | 7 | 8 | 8 | 7 | 1 |
| Instructing | 7 | 8 | 8 | 6 | 2 |
| Negotiation | 1 | 7 | 8 | 9 | -1 |
| Reading Comprehension | 0 | 10 | 8 | 7 | 1 |
| Social Perceptiveness | 0 | 6 | 8 | 9 | -1 |
| Judgment and Decision Making | 4 | 6 | 7 | 6 | 1 |
| Technology Design | 2 | 7 | 7 | 7 | 0 |
| Speaking | 0 | 8 | 7 | 7 | 0 |
| Management of Material Resources | 12 | 3 | 6 | 8 | -2 |
| Learning Strategies | 2 | 2 | 6 | 5 | 1 |
| Monitoring | 22 | 8 | 5 | 6 | -1 |
| Operations Monitoring | 15 | 7 | 5 | 6 | -1 |
| Equipment Selection | 12 | 7 | 4 | 3 | 1 |
| Equipment Maintenance | 9 | 6 | 4 | 4 | 0 |
| Operation and Control | 6 | 8 | 4 | 4 | 0 |
| Repairing | 5 | 8 | 4 | 4 | 0 |
| Time Management | 3 | 6 | 4 | 4 | 0 |
| Active Listening | 0 | 8 | 4 | 4 | 0 |
| Mathematics | 0 | 1 | 4 | 4 | 0 |
| Critical Thinking | 1 | 3 | 3 | 2 | 1 |
| Science | 0 | 3 | 3 | 5 | -2 |
| Quality Control Analysis | 14 | 7 | 2 | 2 | 0 |
| Troubleshooting | 11 | 8 | 2 | 3 | -1 |
| Complex Problem Solving | 8 | 2 | 2 | 2 | 0 |
| Installation | 4 | 7 | 2 | 2 | 0 |
| Active Learning | 1 | 4 | 2 | 2 | 0 |

## Every leaf: top 5 skills by score

| task_id | name | top 5 (global) | top 5 (per_leaf) |
|---|---|---|---|
| 000 | Administer and review polygraph examinations | Active Listening (0.354), Monitoring (0.347), Persuasion (0.308), Reading Comprehension (0.299), Science (0.296) | Active Listening (1.000), Monitoring (0.987), Persuasion (0.945), Reading Comprehension (0.932), Science (0.926) |
| 001 | Coordinate food service operations and clinical nutrition programs | Service Orientation (0.846), Social Perceptiveness (0.769), Writing (0.752), Learning Strategies (0.735), Persuasion (0.658) | Service Orientation (0.929), Writing (0.872), Social Perceptiveness (0.826), Learning Strategies (0.793), Persuasion (0.724) |
| 002 | Provide medical oversight and liaison for detained non-citizens | Service Orientation (0.799), Active Listening (0.673), Social Perceptiveness (0.595), Writing (0.554), Science (0.519) | Service Orientation (0.929), Active Listening (0.808), Social Perceptiveness (0.745), Writing (0.695), Science (0.664) |
| 003 | Administer and manage anesthesia care | Social Perceptiveness (0.838), Operations Monitoring (0.673), Judgment and Decision Making (0.670), Operation and Control (0.646), Speaking (0.613) | Social Perceptiveness (0.770), Science (0.730), Operations Monitoring (0.605), Judgment and Decision Making (0.603), Operation and Control (0.577) |
| 004 | Provide and coordinate patient care | Service Orientation (0.944), Social Perceptiveness (0.617), Writing (0.544), Active Listening (0.475), Persuasion (0.473) | Service Orientation (1.000), Social Perceptiveness (0.667), Writing (0.587), Persuasion (0.556), Speaking (0.541) |
| 006 | Assign work and train crew members | Equipment Maintenance (0.974), Equipment Selection (0.959), Operation and Control (0.921), Operations Monitoring (0.912), Repairing (0.906) | Equipment Maintenance (0.827), Operation and Control (0.728), Equipment Selection (0.707), Repairing (0.658), Operations Monitoring (0.650) |
| 008 | Share nursing knowledge to support safe patient care | Service Orientation (0.950), Social Perceptiveness (0.945), Writing (0.849), Speaking (0.832), Instructing (0.826) | Service Orientation (0.949), Social Perceptiveness (0.938), Writing (0.831), Speaking (0.785), Science (0.774) |
| 010 | Provide physical therapy evaluation and treatment | Service Orientation (0.891), Instructing (0.851), Learning Strategies (0.786), Writing (0.778), Social Perceptiveness (0.700) | Service Orientation (1.000), Instructing (0.903), Learning Strategies (0.824), Writing (0.816), Social Perceptiveness (0.787) |
| 011 | Document patient medical records and notes | Writing (0.866), Active Listening (0.830), Monitoring (0.794), Speaking (0.792), Reading Comprehension (0.757) | Writing (0.891), Active Listening (0.841), Monitoring (0.805), Social Perceptiveness (0.802), Speaking (0.796) |
| 013 | Develop and implement treatment plans | Social Perceptiveness (0.896), Writing (0.874), Speaking (0.830), Persuasion (0.825), Judgment and Decision Making (0.822) | Social Perceptiveness (0.942), Writing (0.867), Persuasion (0.846), Judgment and Decision Making (0.839), Speaking (0.833) |
| 014 | Maintain inventory of supplies and materials | Equipment Maintenance (0.996), Repairing (0.993), Equipment Selection (0.970), Operations Monitoring (0.955), Operation and Control (0.946) | Equipment Maintenance (0.993), Repairing (0.865), Equipment Selection (0.706), Operations Monitoring (0.680), Operation and Control (0.630) |
| 015 | Manage networking and communications portfolio programs | Technology Design (0.898), Operations Analysis (0.891), Management of Financial Resources (0.833), Management of Personnel Resources (0.821), Programming (0.821) | Technology Design (0.835), Operations Analysis (0.770), Programming (0.740), Management of Financial Resources (0.722), Systems Evaluation (0.707) |
| 016 | Interpret and advise on securities laws for investment entities | Management of Financial Resources (0.919), Persuasion (0.812), Reading Comprehension (0.798), Writing (0.732), Judgment and Decision Making (0.700) | Management of Financial Resources (1.000), Persuasion (0.866), Reading Comprehension (0.849), Writing (0.791), Negotiation (0.755) |
| 018 | Investigate accidents and mishaps | Systems Analysis (0.675), Operations Monitoring (0.648), Troubleshooting (0.647), Science (0.615), Monitoring (0.614) | Systems Analysis (0.786), Science (0.731), Operations Monitoring (0.718), Troubleshooting (0.713), Systems Evaluation (0.705) |
| 019 | Plan, conduct, and improve audit programs | Management of Financial Resources (0.934), Systems Evaluation (0.812), Reading Comprehension (0.728), Systems Analysis (0.711), Judgment and Decision Making (0.710) | Management of Financial Resources (0.891), Monitoring (0.747), Systems Evaluation (0.746), Systems Analysis (0.665), Judgment and Decision Making (0.654) |
| 020 | Maintain and analyze accounting records | Management of Financial Resources (0.980), Mathematics (0.825), Reading Comprehension (0.664), Complex Problem Solving (0.571), Programming (0.547) | Management of Financial Resources (1.000), Mathematics (0.670), Reading Comprehension (0.550), Complex Problem Solving (0.501), Programming (0.493) |
| 021 | Participate in meetings, conferences, and projects | Writing (0.947), Speaking (0.917), Instructing (0.909), Negotiation (0.903), Learning Strategies (0.871) | Writing (0.948), Speaking (0.932), Negotiation (0.916), Instructing (0.870), Active Listening (0.804) |
| 031 | Provide legal research, advice and litigation support | Critical Thinking (0.911), Judgment and Decision Making (0.856), Negotiation (0.838), Persuasion (0.783), Writing (0.779) | Critical Thinking (0.934), Judgment and Decision Making (0.909), Negotiation (0.852), Writing (0.829), Persuasion (0.818) |
| 032 | Conduct criminal investigations | Judgment and Decision Making (0.773), Critical Thinking (0.749), Reading Comprehension (0.741), Persuasion (0.740), Negotiation (0.728) | Judgment and Decision Making (0.909), Critical Thinking (0.897), Persuasion (0.880), Reading Comprehension (0.874), Negotiation (0.860) |
| 033 | Prepare and deliver survey reports and analyses | Writing (0.950), Reading Comprehension (0.916), Mathematics (0.845), Speaking (0.834), Critical Thinking (0.798) | Writing (0.935), Reading Comprehension (0.854), Mathematics (0.736), Speaking (0.717), Persuasion (0.671) |
| 034 | Interpret policies and evaluate compliance with regulations | Systems Analysis (0.850), Coordination (0.780), Systems Evaluation (0.752), Persuasion (0.723), Operations Analysis (0.711) | Systems Analysis (0.823), Coordination (0.753), Operations Analysis (0.713), Systems Evaluation (0.703), Persuasion (0.669) |
| 036 | Maintain liaison with external organizations | Negotiation (0.897), Management of Personnel Resources (0.877), Service Orientation (0.787), Coordination (0.734), Speaking (0.710) | Negotiation (1.000), Management of Personnel Resources (0.969), Service Orientation (0.867), Coordination (0.774), Speaking (0.738) |
| 037 | Lead project planning and strategic initiatives | Coordination (0.858), Learning Strategies (0.855), Instructing (0.818), Social Perceptiveness (0.808), Service Orientation (0.778) | Coordination (0.903), Learning Strategies (0.903), Social Perceptiveness (0.870), Instructing (0.858), Persuasion (0.837) |
| 040 | Prepare and submit monthly reports | Monitoring (0.694), Mathematics (0.690), Time Management (0.658), Management of Financial Resources (0.626), Systems Evaluation (0.624) | Monitoring (0.853), Mathematics (0.697), Time Management (0.680), Management of Financial Resources (0.642), Systems Evaluation (0.638) |
| 041 | Maintain and prepare reports and records | Quality Control Analysis (0.866), Systems Evaluation (0.755), Systems Analysis (0.740), Monitoring (0.713), Management of Financial Resources (0.702) | Quality Control Analysis (1.000), Monitoring (0.743), Systems Analysis (0.726), Systems Evaluation (0.724), Management of Financial Resources (0.687) |
| 042 | Develop, deliver, and evaluate training programs | Learning Strategies (0.986), Instructing (0.984), Active Learning (0.929), Management of Personnel Resources (0.923), Writing (0.866) | Instructing (0.996), Learning Strategies (0.991), Active Learning (0.741), Management of Personnel Resources (0.714), Writing (0.604) |
| 043 | Supervise staff and oversee unit operations | Management of Personnel Resources (0.977), Coordination (0.916), Systems Evaluation (0.891), Negotiation (0.887), Systems Analysis (0.844) | Management of Personnel Resources (0.998), Coordination (0.758), Negotiation (0.667), Systems Evaluation (0.665), Management of Financial Resources (0.638) |
| 044 | Administer military personnel programs and advise commanders | Management of Personnel Resources (0.933), Service Orientation (0.708), Learning Strategies (0.687), Systems Evaluation (0.653), Instructing (0.622) | Management of Personnel Resources (1.000), Service Orientation (0.676), Learning Strategies (0.598), Systems Evaluation (0.569), Management of Material Resources (0.546) |
| 045 | Direct and evaluate the work of subordinates | Management of Personnel Resources (0.965), Coordination (0.773), Instructing (0.764), Management of Material Resources (0.742), Time Management (0.739) | Management of Personnel Resources (1.000), Management of Financial Resources (0.615), Management of Material Resources (0.596), Coordination (0.563), Instructing (0.557) |
| 047 | Assess and maintain shipboard weapon and electronic systems | Operation and Control (0.979), Equipment Maintenance (0.971), Equipment Selection (0.948), Operations Monitoring (0.946), Repairing (0.872) | Operation and Control (0.965), Equipment Maintenance (0.932), Equipment Selection (0.840), Operations Monitoring (0.798), Repairing (0.750) |
| 049 | Perform other duties as assigned | Management of Personnel Resources (0.828), Instructing (0.827), Coordination (0.815), Service Orientation (0.773), Persuasion (0.724) | Coordination (0.881), Management of Personnel Resources (0.814), Instructing (0.804), Service Orientation (0.792), Management of Material Resources (0.740) |
| 050 | Install, repair, and maintain electrical distribution systems | Installation (0.996), Equipment Maintenance (0.994), Repairing (0.992), Troubleshooting (0.979), Equipment Selection (0.977) | Installation (0.945), Equipment Maintenance (0.881), Repairing (0.871), Troubleshooting (0.777), Operations Monitoring (0.768) |
| 051 | Develop and coordinate IT policies and requirements | Operations Analysis (0.979), Systems Analysis (0.961), Systems Evaluation (0.952), Programming (0.952), Technology Design (0.936) | Operations Analysis (0.930), Technology Design (0.824), Programming (0.806), Systems Analysis (0.806), Systems Evaluation (0.759) |
| 052 | Develop and manage comprehensive cybersecurity programs | Operations Analysis (0.959), Systems Analysis (0.927), Systems Evaluation (0.896), Programming (0.874), Technology Design (0.853) | Operations Analysis (0.941), Systems Analysis (0.815), Programming (0.808), Systems Evaluation (0.796), Technology Design (0.688) |
| 053 | Provide technical support and customer service | Service Orientation (0.899), Programming (0.889), Negotiation (0.879), Persuasion (0.854), Technology Design (0.845) | Service Orientation (0.840), Technology Design (0.705), Negotiation (0.703), Persuasion (0.687), Programming (0.673) |
| 055 | Configure, secure, and maintain server systems | Programming (0.905), Systems Evaluation (0.889), Systems Analysis (0.869), Installation (0.868), Technology Design (0.856) | Programming (0.808), Installation (0.762), Systems Evaluation (0.656), Technology Design (0.637), Systems Analysis (0.637) |
| 056 | Troubleshoot and resolve technical system problems | Operations Analysis (0.986), Technology Design (0.984), Systems Analysis (0.974), Programming (0.974), Systems Evaluation (0.963) | Programming (0.794), Operations Analysis (0.737), Technology Design (0.725), Troubleshooting (0.699), Systems Analysis (0.690) |
| 057 | Plan and schedule work activities | Management of Financial Resources (0.938), Management of Personnel Resources (0.913), Management of Material Resources (0.902), Coordination (0.875), Time Management (0.860) | Management of Financial Resources (0.818), Time Management (0.780), Management of Personnel Resources (0.771), Complex Problem Solving (0.705), Management of Material Resources (0.678) |
| 058 | Review construction plans and ensure code compliance | Operations Analysis (0.889), Quality Control Analysis (0.849), Management of Material Resources (0.826), Systems Analysis (0.799), Complex Problem Solving (0.706) | Operations Analysis (0.916), Quality Control Analysis (0.856), Management of Material Resources (0.821), Systems Analysis (0.807), Systems Evaluation (0.718) |
| 059 | Analyze costs and prepare cost estimates | Management of Financial Resources (0.959), Operations Analysis (0.932), Mathematics (0.884), Management of Material Resources (0.872), Technology Design (0.864) | Management of Financial Resources (0.997), Operations Analysis (0.853), Mathematics (0.776), Management of Material Resources (0.717), Technology Design (0.703) |
| 060 | Analyze and improve program operations | Programming (0.976), Systems Evaluation (0.960), Operations Analysis (0.955), Systems Analysis (0.940), Management of Financial Resources (0.871) | Programming (1.000), Systems Evaluation (0.900), Operations Analysis (0.854), Systems Analysis (0.816), Management of Financial Resources (0.710) |
| 061 | Develop and manage employee performance standards | Management of Personnel Resources (0.924), Systems Evaluation (0.893), Management of Financial Resources (0.775), Systems Analysis (0.771), Programming (0.770) | Management of Personnel Resources (0.897), Systems Evaluation (0.851), Time Management (0.728), Monitoring (0.695), Management of Financial Resources (0.689) |
| 066 | Advise employees and managers on personnel matters | Management of Personnel Resources (0.959), Negotiation (0.913), Persuasion (0.884), Service Orientation (0.800), Coordination (0.798) | Management of Personnel Resources (1.000), Negotiation (0.861), Persuasion (0.808), Reading Comprehension (0.744), Coordination (0.734) |
| 068 | Provide HR management and advisory services | Management of Personnel Resources (0.982), Management of Financial Resources (0.921), Management of Material Resources (0.837), Service Orientation (0.836), Active Learning (0.822) | Management of Personnel Resources (1.000), Management of Financial Resources (0.719), Service Orientation (0.696), Management of Material Resources (0.634), Active Learning (0.620) |
| 069 | Develop and oversee procurement policies and processes | Negotiation (0.959), Management of Financial Resources (0.939), Management of Material Resources (0.937), Management of Personnel Resources (0.825), Judgment and Decision Making (0.777) | Negotiation (0.919), Management of Financial Resources (0.880), Management of Material Resources (0.831), Judgment and Decision Making (0.700), Management of Personnel Resources (0.686) |
| 072 | Manage position classification and personnel actions | Management of Personnel Resources (0.976), Service Orientation (0.828), Reading Comprehension (0.817), Time Management (0.793), Persuasion (0.788) | Management of Personnel Resources (1.000), Reading Comprehension (0.640), Service Orientation (0.609), Time Management (0.593), Persuasion (0.565) |
