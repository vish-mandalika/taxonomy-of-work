# Sprint 5: statement -> nearest O*NET task (check)

- Hierarchy: `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10_ward_L2-12_L3-5` (46 leaves). Model: `sentence-transformers/all-MiniLM-L6-v2`.
- DB onet_tasks: 18,838 tasks; eval set (Task Statements.xlsx, tasks with a GWA): 18,838.
- Task set differences: none (identical ids, text and SOC).
- Task embeddings: `data/cache/mapping/onet_tasks_35865e433baf2f81.npy` (cache).
- Eval reference: `reports/sprint4_onet_final_summary.csv`, recognised_share 0.9621 at min_sim 0.5. The eval computes it over all embedded statements, not only leaf statements.

## Checks

| check | pass | detail |
|---|---|---|
| rows = statements in hierarchy_leaf_membership | True | 2,034 vs 2,034 |
| no NULL matches | True | 0 NULL cells |
| one row per statement | True |  |
| all-statement share >= 0.5 matches eval recognised_share (4 dp) | True | 0.9621 vs 0.9621 |

## Share of statements matched at cosine >= min_sim

| population | statements | share_cos_ge_0.5 | median_cosine |
|---|---|---|---|
| all embedded statements (eval population) | 2983 | 0.9621 | 0.6437 |
| leaf statements (hierarchy_leaf_membership) | 2034 | 0.9695 | 0.6538 |
| core + provisional (eval's leaves_core) | 1678 | 0.9642 | 0.6502 |
| core only | 1561 | 0.9628 | 0.6494 |
| fallback only | 356 | 0.9944 | 0.672 |

## Per leaf

| leaf | name | statements | share_ge_0.5 | median_cosine | occupations | onet_tasks | top_3_occupations |
|---|---|---|---|---|---|---|---|
| 000 | Administer and review polygraph examinations | 15 | 0.533 | 0.5 | 15 | 15 | Equal Opportunity Representatives and Officers (1); Fraud Examiners, Investigators and Analysts (1); Court, Municipal, and License Clerks (1) |
| 047 | Assess and maintain shipboard weapon and electronic systems | 55 | 0.782 | 0.566 | 29 | 44 | Captains, Mates, and Pilots of Water Vessels (10); Marine Engineers and Naval Architects (10); Explosives Workers, Ordnance Handling Experts, and Blasters (2) |
| 015 | Manage networking and communications portfolio programs | 13 | 0.846 | 0.561 | 11 | 13 | Computer Network Architects (3); Budget Analysts (1); Compensation, Benefits, and Job Analysis Specialists (1) |
| 052 | Develop and manage comprehensive cybersecurity programs | 23 | 0.87 | 0.541 | 14 | 18 | Information Security Engineers (3); Digital Forensics Analysts (3); Computer Systems Engineers/Architects (3) |
| 044 | Administer military personnel programs and advise commanders | 56 | 0.875 | 0.568 | 43 | 45 | Human Resources Managers (4); Advertising and Promotions Managers (2); Airfield Operations Specialists (2) |
| 002 | Provide medical oversight and liaison for detained non-citizens | 17 | 0.882 | 0.552 | 17 | 17 | Clinical Nurse Specialists (1); Child, Family, and School Social Workers (1); Epidemiologists (1) |
| 069 | Develop and oversee procurement policies and processes | 35 | 0.914 | 0.616 | 25 | 30 | Purchasing Agents, Except Wholesale, Retail, and Farm Products (4); Court, Municipal, and License Clerks (3); Purchasing Managers (3) |
| 016 | Interpret and advise on securities laws for investment entities | 12 | 0.917 | 0.615 | 7 | 10 | Investment Fund Managers (3); Financial and Investment Analysts (3); Financial Risk Specialists (2) |
| 021 | Participate in meetings, conferences, and projects | 29 | 0.931 | 0.648 | 26 | 28 | Acute Care Nurses (2); Project Management Specialists (2); Curators (2) |
| 051 | Develop and coordinate IT policies and requirements | 35 | 0.943 | 0.597 | 27 | 32 | Database Administrators (3); Computer Systems Engineers/Architects (3); Information Technology Project Managers (2) |
| 043 | Supervise staff and oversee unit operations | 39 | 0.949 | 0.613 | 29 | 32 | Computer and Information Systems Managers (4); Lodging Managers (3); Security Managers (2) |
| 050 | Install, repair, and maintain electrical distribution systems | 206 | 0.961 | 0.665 | 79 | 129 | Electrical Power-Line Installers and Repairers (32); Electrical and Electronic Engineering Technologists and Technicians (11); Power Plant Operators (10) |
| 056 | Troubleshoot and resolve technical system problems | 26 | 0.962 | 0.624 | 19 | 25 | Computer User Support Specialists (2); Computer Network Support Specialists (2); Computer Systems Engineers/Architects (2) |
| 034 | Interpret policies and evaluate compliance with regulations | 81 | 0.963 | 0.677 | 42 | 58 | Compliance Managers (16); Regulatory Affairs Managers (9); First-Line Supervisors of Material-Moving Machine and Vehicle Operators (6) |
| 031 | Provide legal research, advice and litigation support | 31 | 0.968 | 0.651 | 15 | 20 | Judges, Magistrate Judges, and Magistrates (5); Judicial Law Clerks (4); Fish and Game Wardens (3) |
| 049 | Perform other duties as assigned | 36 | 0.972 | 0.724 | 10 | 10 | First-Line Supervisors of Retail Sales Workers (26); First-Line Supervisors of Entertainment and Recreation Workers, Except Gambling Services (2); Derrick Operators, Oil and Gas (1) |
| 004 | Provide and coordinate patient care | 36 | 0.972 | 0.548 | 20 | 20 | Dietetic Technicians (16); Occupational Therapy Aides (2); Radiation Therapists (1) |
| 037 | Lead project planning and strategic initiatives | 38 | 0.974 | 0.617 | 17 | 17 | Preschool Teachers, Except Special Education (16); Electrical Engineers (3); Education Administrators, Kindergarten through Secondary (3) |
| 068 | Provide HR management and advisory services | 42 | 0.976 | 0.588 | 24 | 28 | Chief Executives (7); Industrial-Organizational Psychologists (6); Human Resources Managers (3) |
| 042 | Develop, deliver, and evaluate training programs | 72 | 0.986 | 0.65 | 47 | 58 | Training and Development Specialists (10); Industrial-Organizational Psychologists (3); Compensation, Benefits, and Job Analysis Specialists (3) |
| 020 | Maintain and analyze accounting records | 129 | 0.992 | 0.663 | 37 | 62 | Accountants and Auditors (31); Treasurers and Controllers (21); Bookkeeping, Accounting, and Auditing Clerks (8) |
| 019 | Plan, conduct, and improve audit programs | 85 | 1.0 | 0.635 | 37 | 45 | Accountants and Auditors (27); Compliance Managers (7); Financial Examiners (6) |
| 013 | Develop and implement treatment plans | 27 | 1.0 | 0.717 | 17 | 20 | Registered Nurses (4); Advanced Practice Psychiatric Nurses (3); Sports Medicine Physicians (2) |
| 018 | Investigate accidents and mishaps | 79 | 1.0 | 0.687 | 33 | 47 | Health and Safety Engineers, Except Mining Safety Engineers and Inspectors (12); Locker Room, Coatroom, and Dressing Room Attendants (6); Human Factors Engineers and Ergonomists (6) |
| 001 | Coordinate food service operations and clinical nutrition programs | 176 | 1.0 | 0.672 | 18 | 32 | Dietitians and Nutritionists (84); Dietetic Technicians (28); Fitness and Wellness Coordinators (18) |
| 003 | Administer and manage anesthesia care | 14 | 1.0 | 0.735 | 8 | 12 | Anesthesiologists (4); Nurse Anesthetists (4); Prosthodontists (1) |
| 032 | Conduct criminal investigations | 60 | 1.0 | 0.653 | 20 | 30 | Fraud Examiners, Investigators and Analysts (19); Detectives and Criminal Investigators (8); Customs and Border Protection Officers (5) |
| 014 | Maintain inventory of supplies and materials | 23 | 1.0 | 0.699 | 19 | 20 | Aircraft Mechanics and Service Technicians (3); Electrical and Electronic Engineering Technologists and Technicians (2); Maintenance and Repair Workers, General (2) |
| 011 | Document patient medical records and notes | 50 | 1.0 | 0.683 | 13 | 13 | Substance Abuse and Behavioral Disorder Counselors (19); Critical Care Nurses (18); Physical Therapist Assistants (2) |
| 006 | Assign work and train crew members | 20 | 1.0 | 0.7 | 12 | 12 | Motorboat Operators (5); Derrick Operators, Oil and Gas (3); Industrial Machinery Mechanics (2) |
| 008 | Share nursing knowledge to support safe patient care | 42 | 1.0 | 0.673 | 18 | 22 | Occupational Therapy Assistants (6); Dietetic Technicians (5); Clinical Nurse Specialists (4) |
| 010 | Provide physical therapy evaluation and treatment | 46 | 1.0 | 0.666 | 16 | 27 | Physical Therapists (9); Physical Therapist Assistants (8); Physical Therapist Aides (5) |
| 045 | Direct and evaluate the work of subordinates | 25 | 1.0 | 0.705 | 15 | 15 | Industrial Production Managers (5); Wind Energy Operations Managers (3); Radiologic Technologists and Technicians (2) |
| 041 | Maintain and prepare reports and records | 17 | 1.0 | 0.656 | 14 | 15 | Compliance Managers (2); Police and Sheriff's Patrol Officers (2); Security Managers (2) |
| 036 | Maintain liaison with external organizations | 14 | 1.0 | 0.594 | 13 | 13 | Emergency Management Directors (2); Social and Community Service Managers (1); Government Property Inspectors and Investigators (1) |
| 040 | Prepare and submit monthly reports | 16 | 1.0 | 0.658 | 14 | 14 | First-Line Supervisors of Landscaping, Lawn Service, and Groundskeeping Workers (2); Correspondence Clerks (2); Payroll and Timekeeping Clerks (1) |
| 033 | Prepare and deliver survey reports and analyses | 15 | 1.0 | 0.659 | 13 | 15 | Survey Researchers (2); Surveyors (2); Clinical Data Managers (1) |
| 057 | Plan and schedule work activities | 54 | 1.0 | 0.699 | 31 | 35 | First-Line Supervisors of Firefighting and Prevention Workers (5); First-Line Supervisors of Office and Administrative Support Workers (4); Project Management Specialists (4) |
| 055 | Configure, secure, and maintain server systems | 14 | 1.0 | 0.621 | 12 | 12 | Online Merchants (3); Penetration Testers (1); Security Management Specialists (1) |
| 053 | Provide technical support and customer service | 14 | 1.0 | 0.69 | 8 | 9 | Sales Representatives, Wholesale and Manufacturing, Technical and Scientific Products (5); Computer Network Architects (2); First-Line Supervisors of Entertainment and Recreation Workers, Except Gambling Services (2) |
| 059 | Analyze costs and prepare cost estimates | 28 | 1.0 | 0.673 | 23 | 25 | Cost Estimators (3); Robotics Engineers (2); Project Management Specialists (2) |
| 058 | Review construction plans and ensure code compliance | 31 | 1.0 | 0.7 | 20 | 23 | Construction and Building Inspectors (3); Construction Managers (3); Health and Safety Engineers, Except Mining Safety Engineers and Inspectors (2) |
| 061 | Develop and manage employee performance standards | 56 | 1.0 | 0.694 | 20 | 23 | Clinical Data Managers (19); Nannies (5); Fire Inspectors and Investigators (4) |
| 060 | Analyze and improve program operations | 50 | 1.0 | 0.648 | 32 | 39 | Social and Community Service Managers (7); Software Quality Assurance Analysts and Testers (5); Computer Numerically Controlled Tool Programmers (3) |
| 066 | Advise employees and managers on personnel matters | 17 | 1.0 | 0.663 | 11 | 14 | First-Line Supervisors of Firefighting and Prevention Workers (3); Labor Relations Specialists (2); Human Resources Specialists (2) |
| 072 | Manage position classification and personnel actions | 35 | 1.0 | 0.625 | 18 | 24 | Compensation, Benefits, and Job Analysis Specialists (6); Human Resources Managers (4); Health and Safety Engineers, Except Mining Safety Engineers and Inspectors (3) |
