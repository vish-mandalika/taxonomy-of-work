# Sprint 4 cluster review pack

Run `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10` (reference seed topics). Read-only: built from `persistent_topics`, `persistent_membership`, `topic_fallback`, `statements` and `postings`.

- Fallback setting: global p10 threshold, min_margin 0.05.
- Contrast rule v1: persistent topics, excluding 043, 034, 044 and any topic with fallback growth > 50%; highest persistence, ties -> highest own-centroid p10. Picks: 000, 004.
- **Contrast rule v2** (used): rule v1 plus n_postings >= 5 and n_agencies >= 3. Picks: **060**, **068**.
- Source diversity is over core statements; every persistent topic is in `reports/sprint4_topic_diversity.csv`. Low diversity = n_postings ≤ 3 or top-text share ≥ 0.3 (6 of 43 topics).
- Samples are random unique texts (seed 42, reset per topic), not nearest-to-centroid; `(×n)` = the text occurs in n statements.
- Low-margin partners are computed from `topic_fallback` (pool statements with margin < 0.05).
- Posting titles count statements (core + fallback) per title.

## Flagged by the fallback step

### 043 — branch, division, oversight, provide oversight, execution

| | |
|---|---|
| topic_id | `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10:043` |
| top 10 keywords | branch, division, oversight, provide oversight, execution, leadership, assigned, assigned division, branch research, cft |
| core size | 23 statements (23 unique texts) |
| fallback size | 16 statements (growth 69.6%) |
| persistence | 1.000 |
| own-centroid p10 | 0.6068 |
| source diversity (core) | 18 postings, 15 agencies; top posting 13%, top text 4% of statements |

#### Core statements (10 random of 23 unique texts)

- Organize and summarizing information for the branch or division chief to use in meetings or conferences
- Provide oversight and mentorship of all employees in the branch to ensure technical and career development progress
- Lead, planning, organizing, directing, and coordinating the activities of the Division, ensuring the organization's goals and objectives are achieved
- Provide program resource and execution guidance and oversight, as well as planning, technical direction, and personnel management for the assigned division
- Determine the strategic for Branch research, monitors the progress of existing research programs, determines the scientific and specific Navy importance of the work, and develops the new Branch research areas
- Provide oversight and guidance to support technical, programmatic, and administrative operations within the Division
- Ensure NSWC PHD leadership is apprised of status and concerns, in the execution of various administrative functions
- Maintain awareness of C2 CFT activities, upcoming events and activities; coordinates with Center leadership to provide required inputs and responses to the CFT
- Provide oversight, guidance and training on SharePoint to unit members
- Direct and coordinate the work of other team members and oversee all related administrative and logistical matters

#### Fallback statements (5 random of 15 unique texts)

- [0.656, noise] Provide leadership for a team of investigators, which entails the distribution of assigned work, coordination and quality assurance of investigative operations, monitoring status and progress of assignments, and resolving conflicts and issues as they arise
- [0.639, noise] Communicate the organizationâs mission, vision, and values to the team and ensures they are integrated into team goals, objectives, work plans, products and services
- [0.693, non_persistent] Supervise the Contracting Operations Division in support of the Contracting Departments mission as assigned by the Chief of the Contracting Office (CCO)/Department Head
- [0.574, noise] Perform advanced engineering functions, often in a leadership capacity, while conducting engineering and analytical surveillance
- [0.610, non_persistent] Perform duties as the Directorate of Aviation Operations Ground Safety Officer, essential to the promotion of a safe work environment through a comprehensive set of responsibilities

#### Top low-margin partners (126 pool statements with margin < 0.05 involve this topic)

- **044** army, military, dod, air force, personnel: 21 statements (20 texts)
- **036** liaison, organizations, maintain, maintain liaison, private: 14 statements (14 texts)
- **037** lead, initiatives, project, process improvement, planning: 10 statements (10 texts)

#### Most common posting titles (39 statements, core + fallback)

1. MANAGER: 4
2. Auditor, Directorate Operating Officer: 3
3. SUPERVISORY CONTRACT SPECIALIST: 3
4. TECHNICAL PROJECT MANGER (ADMINISTRATIVE/TECHNICIAL): 2
5. SUPERVISOR: 2

### 034 — compliance, policies, regulations, procedures, policies procedures

| | |
|---|---|
| topic_id | `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10:034` |
| top 10 keywords | compliance, policies, regulations, procedures, policies procedures, ensure, regulatory, ensure compliance, policy, applicable |
| core size | 49 statements (47 unique texts) |
| fallback size | 34 statements (growth 69.4%) |
| persistence | 1.000 |
| own-centroid p10 | 0.5246 |
| source diversity (core) | 45 postings, 28 agencies; top posting 6%, top text 4% of statements |

#### Core statements (10 random of 47 unique texts)

- Analyze information and determine whether prior service is creditable per governing regulations and via mathematical computation
- Interpret and ensure compliance with publications, instructions, notices, local directives and changes thereto as appropriate
- Develop and update policies and procedures and establishes and oversees a system for regulatory compliance (×2)
- Analyze operating procedures to identify areas of potential non-compliance; explains discrepancies; and provides authoritative policy interpretation to ensure modification of existing operations to comply with regulations
- Ensure adherence to program performance requirements by maintaining compliance with cost, schedule, and performance metrics as outlined by functional and technical stakeholders
- Consult with other Library of Congress organizations for compatibility with existing systems and policies
- Manage union relationships, overall Division customer satisfaction, resource budgeting and execution, and management of compliance items within the Division
- Develop and implement policies, procedures, and regulations related to Risk Management Framework requirements in pursuit of Authorizations to Operate
- Monitor regulatory environment to anticipate changing priorities, program objectives, staffing and financial resources
- Serve as Integrated Risk Management (IRM) Coordinator responsible for facilitating an effective governance process, oriented toward compliance with DON and SSP IRM Programs

#### Fallback statements (5 random of 29 unique texts)

- [0.565, non_persistent] Provide litigation legal support to the regulatory permit program
- [0.618, noise] Review proposed policy, regulations, and procedural changes to determine impact for various users or workgroups
- [0.590, noise] Assess Treasury-wide operations and activities for effectiveness and compliance with policies and guidelines through program reviews and targeted assessments
- [0.551, noise] Provide professional, authoritative interpretations to higher level PVAHCS leadership regarding Federal safety standards to resolve conflicts, controversies, and disputes over the applicability of Federal standards, particularly where Arizona state policies potentially conflict with Federal regulations
- [0.638, noise] Serve as the Responsible Official (RO), providing enterprise oversight to ensure compliance with the Federal Select Agent Program regulations

#### Top low-margin partners (116 pool statements with margin < 0.05 involve this topic)

- **018** accidents, injury, accident, incidents, causes: 16 statements (15 texts)
- **069** procurement, department, procurement contracting, treasury, contracting: 12 statements (12 texts)
- **066** disciplinary, employees, relations, provide advice, relations issues: 12 statements (11 texts)

#### Most common posting titles (83 statements, core + fallback)

1. General Attorney (Tax) (Senior Counsel): 3
2. PROGRAM ANALYST: 3
3. HUMAN RESOURCES SPECIALIST (HRD): 3
4. PROCUREMENT ANALYST: 3
5. Lineman Foreman I: 3

### 044 — army, military, dod, air force, personnel

| | |
|---|---|
| topic_id | `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10:044` |
| top 10 keywords | army, military, dod, air force, personnel, air, force, reserve, commanders, guidance |
| core size | 41 statements (41 unique texts) |
| fallback size | 17 statements (growth 41.5%) |
| persistence | 1.000 |
| own-centroid p10 | 0.5784 |
| source diversity (core) | 20 postings, 18 agencies; top posting 17%, top text 2% of statements |

#### Core statements (10 random of 41 unique texts)

- Provide care and supervision, oversight, and accountability for program participants in compliance with the Department of Defense (DoD), NAF Component, and local installation command policies, guidance, and standards
- Advise and assist boards/panel members in resolving military personnel law issues in a manner consistent with statute and DAF policy as interpreted by the Office of The Judge Advocate General or the Air Force Office of the General Counsel
- Serve as advisor to wing/unit commanders on deployment programs
- Develop internal administrative policies, procedures, and/or guidelines to coincide with new business processes of the Integrated Personnel and Pay System - Army (IPPS-A)
- Conduct test for military and commercial systems/programs
- Interpret policy and provides procedural guidance to commanders, first sergeants, supervisors, and staff members regarding Career Development programs
- Manage the Air Force Personnel Records System
- Ensure assigned area achieves and maintains standards for DoD certification and national accreditation or equivalent
- Develop and monitor the internal recognition program and assists the FM in nominating deserving personnel for local and higher headquarters awards
- Provide legal guidance and advice to SAFPC, the BCMR, the DRB, the DARB, the AFRBA Director, and other senior management officials on military records

#### Fallback statements (5 random of 16 unique texts)

- [0.662, noise] Contribute to the development, maintenance/evolution, and execution of Command policy, strategy, and initiatives in support of today's mission as well as the evolution of mission to support tomorrow's warfighters
- [0.588, non_persistent] Serve as Supervisory Contract Specialist, Division Chief, with an Unlimited Contracting Officer's Warrant, Air Force Nonappropriated Fund Procurement Purchasing Office (AFNAFPO)
- [0.588, noise] Conduct facility Standard Army Safety and Occupational Health Inspections (SASOHI) to evaluate compliance with safety standards, document findings, coordinate with maintenance teams for timely repairs, and ensure corrective actions are completed
- [0.770, noise] Coordinate with external agencies and prepares and revises safety instructions, guides, and taskers that are relevant to higher Army headquarters, States, contractor, and subordinate installation employees
- [0.586, non_persistent] Participate in established Air Force Occupational Safety Programs to Include Hazard Abatement, Confined Space, Ergonomics, etc

#### Top low-margin partners (77 pool statements with margin < 0.05 involve this topic)

- **043** branch, division, oversight, provide oversight, execution: 21 statements (20 texts)
- **047** warfare, drydock, weapon, systems, ship: 13 statements (13 texts)
- **036** liaison, organizations, maintain, maintain liaison, private: 5 statements (5 texts)

#### Most common posting titles (58 statements, core + fallback)

1. HR SPEC (MIL): 7
2. HUMAN RESOURCES SPECIALIST (MILITARY): 6
3. Human Resources Specialist (Information Systems/Military): 4
4. Attorney-Adviser (General): 4
5. Management Analyst (CYS) NF-05: 4

## Contrast topics (rule v2)

### 060 — program, program operations, effectiveness, research, improvement

| | |
|---|---|
| topic_id | `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10:060` |
| top 10 keywords | program, program operations, effectiveness, research, improvement, effectiveness program, programs, analyses, operations, resource |
| core size | 35 statements (35 unique texts) |
| fallback size | 15 statements (growth 42.9%) |
| persistence | 1.000 |
| own-centroid p10 | 0.6504 |
| source diversity (core) | 26 postings, 21 agencies; top posting 14%, top text 3% of statements |

#### Core statements (10 random of 35 unique texts)

- Program objectives and performance improvement strategies
- Implement changes needed to effect improvement in overall operations and/or to correct program deficiencies
- Manage program operations, including resource allocation, budgeting, performance monitoring, and process improvement
- Participate with the agency Regional Administrator and top Regional staff in program planning, evaluation, redirection and modification of policy and program criteria
- Monitor the progress of program performance through field visits; trend analyses; coordinntion with Headquarters, regional or field components; and interfaces with external Government and industry groups
- Monitor and review financial and historical performance of the specific programs
- Design, plan, and facilitate Continuous Improvement/Innovation (CI2) events, manpower assessments, management surveys, and research projects, providing advisory services of a wide variety on substantive issues with extensive scope, complexity, and impact, assessing the overall effectiveness of program operations
- Perform analytical and evaluative work associated with program activities
- Develop program benchmarks for program operations
- Identify and integrate significant policies, procedures, practices and systems that may impact assigned programs

#### Fallback statements (5 random of 15 unique texts)

- [0.742, non_persistent] Review plans, reports and provides recommendations to improve program operations, internal controls, rules and regulations
- [0.666, noise] Analyze management operations to identify problems, evaluate alternatives, recommend options, manage risks, and evaluate programmatic and operational decisions
- [0.645, non_persistent] Execute highly technical and difficult management and program reviews and investigations
- [0.695, non_persistent] Plan, direct, coordinate, evaluate and report financial, programmatic and technical issues relative to planning, programming, budgeting, and funding excursions for systems
- [0.702, noise] Review new or proposed legislation, regulations, or policies, focusing on the potential impact on programs, operations, and/or management within a specific functional or program area

#### Top low-margin partners (65 pool statements with margin < 0.05 involve this topic)

- **051** database, software, information, agency wide, agency: 9 statements (9 texts)
- **037** lead, initiatives, project, process improvement, planning: 8 statements (8 texts)
- **059** cost, cost estimates, estimates, analysis, perform cost: 6 statements (6 texts)

#### Most common posting titles (50 statements, core + fallback)

1. Program Analyst: 6
2. Supervisory Program Analyst NF-04: 5
3. Management and Program Analyst: 4
4. Supervisory Safety & Occupational Health Specialist: 3
5. Management & Program Analyst: 3

### 068 — hr, human, human resources, resources, human resource

| | |
|---|---|
| topic_id | `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10:068` |
| top 10 keywords | hr, human, human resources, resources, human resource, serve, advisory services, management, hris, hrd |
| core size | 37 statements (37 unique texts) |
| fallback size | 5 statements (growth 13.5%) |
| persistence | 1.000 |
| own-centroid p10 | 0.6327 |
| source diversity (core) | 21 postings, 18 agencies; top posting 14%, top text 3% of statements |

#### Core statements (10 random of 37 unique texts)

- Administer NZCBI’s human resource information management through computer systems and technology
- Advise and consult with HRSP/JTFA leadership and others on the status of all cases and matters
- Analyze data and subsequent determinations regarding any number of human resources matters that may involve or affect AGRs, drill status guardsmen, and/or family members
- Manage the daily operations of the HRIS Unit with the responsibility for integrating and coordinating all areas of the HRIS systems
- Provide and coordinate clinical related Employee Health services working in conjunction with the Human Resources department
- Provide human resources management (military) advisory services to commanders and staff on all Career Development programs
- Serve as advisor to commanders on assigned unit human resources (HR) programs
- Serve as a technical expert on classification matters, advising HR Liaisons and/or managers on program requirements and practices
- Serve as trusted agent and expert advising senior management within the HAF on affirmative employment, staffing, recruitment and placement, compensation and pay, benefits, classification, and employee development relating to GS, DCIPS, WG, and other pay schedule positions
- Serve as Team Lead for HR staff engaged in personnel action and payroll processing using HR Connect and the National Finance Center (NFC) system

#### Fallback statements (5 random of 5 unique texts)

- [0.677, noise] Perform a wide variety of human resources management duties and administer the EOD (entry-on-duty) process
- [0.600, noise] Oversee the Executive Resources Division (AHR-200), which is responsible for providing a full range of life cycle executive resources programs and support for FAA executives to include career and non-career Executives and the agency's Chief Scientist and Technical Advisor cadre
- [0.673, noise] Research human resource laws, policies, regulations, and reference material, analyzes information, selects appropriate approach, and recommends corrective action
- [0.647, noise] Collaborate with the FAA Administrator's Office on various executive policy initiatives, as well as other organizations within the Office of Human Resource Management (AHR)
- [0.758, noise] Plan, organize, direct, coordinate, review, and evaluate the work of subordinate HR staff

#### Top low-margin partners (26 pool statements with margin < 0.05 involve this topic)

- **072** position, classification, positions, position management, management: 6 statements (6 texts)
- **037** lead, initiatives, project, process improvement, planning: 4 statements (4 texts)
- **044** army, military, dod, air force, personnel: 4 statements (4 texts)

#### Most common posting titles (42 statements, core + fallback)

1. Human Resources Specialist: 5
2. HR SPEC (MIL): 5
3. Program Analyst: 4
4. Supervisory Human Resources Specialist (HRIS): 4
5. HUMAN RESOURCES SPECIALIST: 3

## Persistent, low source diversity

Rule v1 picks that fail the v2 diversity filter: persistence alone rewards topics built from one posting, one agency or one repeated template.

### 000 — polygraph, examinations, foreign, dea, polygraph support

| | |
|---|---|
| topic_id | `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10:000` |
| top 10 keywords | polygraph, examinations, foreign, dea, polygraph support, polygraph examinations, examiners, assist polygraph, polygraph program, specific |
| core size | 15 statements (15 unique texts) |
| fallback size | 0 statements (growth 0.0%) |
| persistence | 1.000 |
| own-centroid p10 | 0.7518 |
| source diversity (core) | 1 postings, 1 agencies; top posting 100%, top text 7% of statements |

#### Core statements (10 random of 15 unique texts)

- Provide training to DEA HQS and field elements regarding the Polygraph Support Section's capabilities and mission
- Lead foreign polygraph support teams who are assigned to conduct foreign screening polygraphs in support of DEA's SIU/VU program
- Coordinate foreign polygraph support requests with OFP and respective country offices, and assign team leaders and examiners, as required
- Assist the Polygraph Program Manager with monitoring unit-wide statistical trends and reporting negative trends to appropriate sections, when necessary
- Administer all exam types utilized by the DEA Polygraph Support Section, including full scope/expanded scope pre-employment examinations, foreign screening examinations, counterintelligence screening examinations, and specific issue examinations
- Conduct second-level QC reviews for polygraph examinations containing suspected countermeasures signatures
- Administer polygraph examinations to "legacy" applicants and other applicants who present a conflict of interest for GS-1811-13 examiners
- Administer specific-issue polygraph examinations in support of OPR investigations, when requested
- Assist the Polygraph Program Manager with the oversight and administration of the Polygraph Internship Program
- Review and approve for closure polygraph examination files, including reviewing all allied documents for accuracy and completeness, and adherence to all Federal and DEA-specific policies and best practices

#### Fallback statements (0 random of 0 unique texts)

- none

#### Top low-margin partners (11 pool statements with margin < 0.05 involve this topic)

- **018** accidents, injury, accident, incidents, causes: 3 statements (3 texts)
- **019** audit, audits, auditors, internal, agency: 3 statements (3 texts)
- **002** ihsc, medical, non, detained non, detained: 1 statements (1 texts)

#### Most common posting titles (15 statements, core + fallback)

1. Criminal Investigator - Polygraph Coordinator: 15

### 004 — veteran, veterans, care, care veterans, quality care

| | |
|---|---|
| topic_id | `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10:004` |
| top 10 keywords | veteran, veterans, care, care veterans, quality care, community, treatment, homes, patient driven, improvement safe |
| core size | 34 statements (20 unique texts) |
| fallback size | 2 statements (growth 5.9%) |
| persistence | 1.000 |
| own-centroid p10 | 0.6606 |
| source diversity (core) | 28 postings, 1 agencies; top posting 15%, top text 41% of statements |

#### Core statements (10 random of 20 unique texts)

- Meet the needs of the internal and external customers while supporting VA missions
- Order appropriate Durable Medical Equipment and instructs Veteran in the safe use of the equipment
- Supervise physical therapy assistant in Veteran's plan of care
- Serve as a liaison to both internal and community providers and is responsible for managing the care of the Veteran throughout the consult process
- Serve as a resource person to the Community and/or the Facility in matters related to Physical Therapy, the delivery of health care, and the needs of the veteran population
- Provide services to veterans who may have undergone surgery and/or have multiple interacting acute and chronic medical conditions
- Provide Clinically appropriate treatment programs for client evaluation and treatment, within Veterans Administration Medical Center, with great autonomy
- Ensure continuous improvement of safe and quality care Veterans
- Develop and coordinate educational materials for the caregiver of the disabled veteran to prevent premature institutionalization and promote safety in the home environment (×2)
- Ensure continuous improvement of safe and quality care of Veterans (×14)

#### Fallback statements (2 random of 2 unique texts)

- [0.600, non_persistent] Evaluate care and outcomes to ensure timely and appropriate provision of services
- [0.605, noise] Coordinate Veteran schedule with other interdisciplinary team members

#### Top low-margin partners (15 pool statements with margin < 0.05 involve this topic)

- **008** nursing, care, nursing care, support colleagues, sharing provide: 5 statements (5 texts)
- **010** physical, therapy, physical therapy, treatment, pt: 2 statements (2 texts)
- **018** accidents, injury, accident, incidents, causes: 2 statements (2 texts)

#### Most common posting titles (36 statements, core + fallback)

1. Dietitian (Clinical): 10
2. Physical Therapist: 8
3. SUPERVISORY PHYSICAL THERAPIST: 2
4. Registered Nurse -Community Care Coordinator: 2
5. Dietitian HBPC: 2
