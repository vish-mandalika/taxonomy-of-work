# Sprint 3 clustering shortlist

Input: {'kind': 'task', 'extractor': 'rules', 'prompt_version': 'rules-v2'}, 2,655 unique texts / 2,983 statements. Filters: stability ≥ 0.6, largest ≤ 20%, 15–100 clusters, HDBSCAN noise ≤ 30%. Ranked by silhouette; ties within 0.005 go to more clusters.

## hdbscan: 11 of 48 runs pass the filters

### `rules-v2_hdbscan_u5n15_mcs10_ms5`
clusters **60** | noise **28.25%** of texts (27.52% of statements) | silhouette 0.0917 | stability ARI 0.9285 (min 0.9206) | largest 9.13% | median topic size 24 statements

- **001** (174 stmts): nutrition, food, section, food operations, operations section
    - Coordinate food service operation policies and procedures with clinical nutrition management, nursing and other services, as applicable
    - Provide administrative management and direction of the Clinical Nutrition Section
    - Collaborate with the clinical nutrition staff, bridging the work of the food service section with the nutritional care plans for Veterans
- **007** (25 stmts): nursing, care, nursing care, support colleagues, sharing provide
    - Support colleagues and other nurses through knowledge sharing to provide safe, quality specialty nursing care
    - Contribute ideas and recommendations for the establishment of standards of care, policies, and objectives for the enhancement of nursing
    - Support the daily operations of the nursing service providing partnerships and coverage to Service Chiefs and to Nursing Executive Leadership as deeme
- **017** (19 stmts): payment, documents, vendor, gaming, documentation
    - Review accounting and pay documents, travel vouchers, and vendor payments to ensure supporting documentation is proper and valid
    - Assist in preparing and certifying documents relating to leave, per diem, material purchases, tools and equipment requests, and other paperwork
    - Examine records, books, ledgers, purchase vouchers, inventory receipts and other documents with oversight to determine if transactions are properly su
- **040** (14 stmts): ic, cybersecurity, security, security program, information security
    - Serve as the IC's focal point for whole-of-government cybersecurity initiatives, coordinating across the IC to deliver a comprehensive response to dir
    - Provide authoritative advice, guidance, and consultation regarding all aspects of security and integrating the cybersecurity program with other Agency
    - Lead, develop, and maintain an overarching and comprehensive information security program for the integrated IC IE as the primary duty
- **047** (14 stmts): improvements, performance, performance indicators, process performance, increasing
    - Perform complex projects, which may include analysis of operational processes requiring application of statistical methodologies to measure, evaluate,
    - Develop study/project methodology and identifies the operational and analytical techniques for accomplishment or project objectives to produce finding
    - Evaluate processes and procedures to identify efficiencies and enhance solutions by increasing quality, reducing cost, and/or increasing technical per

### `rules-v2_hdbscan_u5n30_mcs10_ms5`
clusters **50** | noise **29.53%** of texts (28.83% of statements) | silhouette 0.0889 | stability ARI 0.9305 (min 0.9012) | largest 10.21% | median topic size 27 statements

- **001** (11 stmts): anesthesia, anesthetic, pre, patients, patient
    - Develop and implement a comprehensive anesthesia plan of care for patients requiring local, regional, general, and monitored anesthesia both inside an
    - Perform pre-anesthesia evaluations, preparing anesthesia plan, delivering all forms of anesthesia, and following up on all general anesthesia cases
    - Perform pre-anesthetic patient history and physical, including the collection of preoperative consults and data from which an appropriate anesthetic p
- **007** (17 stmts): crew, lineman foreman, foreman iii, lineman, foreman
    - Determine what orientation, instruction, and training members of the crew, including assigned Apprentices, need in proper work and safety practices an
    - Assist in instructing crew in proper work and safety practices
    - Ensure that the crew has clear work assignments and understands what is expected of them
- **017** (28 stmts): lead, initiatives, strategic planning, management, strategies lead
    - Lead research and analysis into management issues and initiatives in order to recommend appropriate resolution strategies
    - Lead and represent both the team and management during all phases of the development process, including planning, design, testing, and deployment revi
    - Lead activities in the implementation of new initiatives
- **040** (40 stmts): hr, human, human resources, resources, human resource
    - Serve as a key advisor to senior leadership, supervisors, specialists and employees on all appropriate actions offering wide range of alternatives rel
    - Serve as a HR advisor/principal assistance on a full range of civilian HR personnel matters/functions, performance management, civilian awards and a v
    - Provide consulting and advisory services to complex organizations, applying HR knowledge to advise management on a range of HR functions and resolve r
- **047** (11 stmts): negotiation, contracts, negotiate, pre, negotiation memorandum
    - Plan negotiation strategy, conducts and leads negotiations conducted with contractors to develop rates, terms and delivery
    - Serve as a lead negotiator, developing a pre-negotiation position, determining the types of contracts and negotiation authority to be used, preparing 
    - Negotiate, administer and manage contracts and agreements for assigned projects

### `rules-v2_hdbscan_u5n15_mcs10_ms1`  ← rule pick
clusters **88** | noise **26.18%** of texts (25.91% of statements) | silhouette 0.088 | stability ARI 0.8059 (min 0.7513) | largest 3.42% | median topic size 19 statements

- **003** (17 stmts): crew, foreman, lineman, foreman iii, lineman foreman
    - Assist in instructing crew in proper work and safety practices
    - Determine what orientation, instruction, and training members of the crew, including assigned Apprentices, need in proper work and safety practices an
    - Ensure that the crew has clear work assignments and understands what is expected of them
- **014** (24 stmts): care, patient, patient care, health, home
    - Assess, plan, implement, and evaluate care based on specific components
    - Deliver and coordinate safe, efficient, and effective patient care across all facility areas
    - Participate in unit-based activities to improve and deliver cost effective patient care
- **031** (27 stmts): reports, monthly, reporting, survey, data
    - Prepare a variety of reports and presentations for management on the results of administrative studies or surveys
    - Create, build, and execute standard recurring and specialized reports to provide information in response to management inquiries
    - Prepare data and reports for purposes of providing progress status to other Resident and District Office elements, upward reporting and customers' org
- **035** (56 stmts): training, competency, apprentice, craft, develop
    - Identify, plan, and implement Training
    - Plan, develop and validate training
    - Provide training and guidance to apprentices and others as assigned
- **081** (39 stmts): financial, accounting, reporting, financial reporting, integrity
    - Analyze and measure the effectiveness and efficiency of financial operations; reliability of financial reporting; compliance with policies, regulation
    - Develop accounting structures to meet regulatory requirements; advise management on financial data compliance, including resolution of problems
    - Review, analyze and evaluate financial management information, performance measurement indicators, and internal controls to ensure accounting operatio

### `rules-v2_hdbscan_u10n30_mcs15_ms1`
clusters **47** | noise **23.2%** of texts (22.29% of statements) | silhouette 0.0876 | stability ARI 0.9913 (min 0.987) | largest 13.05% | median topic size 36 statements

- **001** (17 stmts): ihsc, medical, non, detained non, detained
    - Provide medical consultation services for the incumbent's assigned area of responsibility (AOR) Field Office Director (FOD) and relevant field office 
    - Investigate complaints, conducts formal medical record reviews, and devises formal response reports related to detained non-citizen health care in res
    - Provide orientation and ongoing training and guidance to respective custody and medical staff in non-IHSC facilities regarding medical standards and a
- **007** (21 stmts): nursing, nursing care, care, sharing provide, knowledge sharing
    - Support colleagues and other nurses through knowledge sharing to provide safe, quality specialty nursing care
    - Contribute ideas and recommendations for the establishment of standards of care, policies, and objectives for the enhancement of nursing
    - Support colleagues through knowledge sharing to provide safe, quality nursing care
- **015** (73 stmts): audit, audits, auditors, agency, external
    - Provide technical guidance to the Agency officials and staff who are involved with audits on all aspects of audit execution to ensure timely and effec
    - Provide strategic direction and leadership of audit, inspection, and/or evaluation scope and impact
    - Serve as an expert in a wide variety of audit related activities and analyzes and interprets legislation and departmental and agency policies
- **017** (29 stmts): reports, monthly, report, prepare, reviews
    - Maintain a schedule of all reports, audits, inspections, and internal control reviews
    - Ensure that appropriate reports and records are maintained and submitted to include initiating drawing revisions and upkeep of established maintenance
    - Prepare final report or assigned portion of report, showing apparent violations, and recommends penalties and abatement dates
- **040** (50 stmts): construction, specifications, contractor, contract, plans specifications
    - Develop specifications and scopes-of-work for contractors
    - Coordinate with project delivery team members in the planning, design, cost engineering, construction acquisition, and environmental considerations
    - Provide recommendations and guidance based on literature review, guide specifications, and industrial/research activities to Project Managers, Design 

### `rules-v2_hdbscan_u5n30_mcs25_ms5`
clusters **21** | noise **25.24%** of texts (25.01% of statements) | silhouette 0.0829 | stability ARI 0.9997 (min 0.9996) | largest 13.45% | median topic size 75 statements

- **000** (175 stmts): food, nutrition, section, food operations, service
    - Coordinate food service operation policies and procedures with clinical nutrition management, nursing and other services, as applicable
    - Provide administrative management and direction of the Clinical Nutrition Section
    - Direct and support the provision of nutrition therapy and food service programs by directly supervising the production manager and Nutrition Communica
- **003** (151 stmts): accounting, financial, accounts, internal, analyze
    - Maintain accounting records, prepare, analyze, and interpret financial statements and modification of systems
    - Identify problem areas and determines actions required to improve operating program effectiveness and/or maintain the integrity of accounting records 
    - Review and analyze programs and procedures related to receiving, controlling, validating, recording, and reporting accounting transactions affecting t
- **007** (148 stmts): legal, criminal, investigations, law, enforcement
    - Provide direction in conducting criminal investigative functions and oversight of the law enforcement bureaus
    - Provide advice, counsel, and training to operational and administrative elements of the USCP, regarding criminal investigations, threat analysis, Firs
    - Coordinate and conduct joint investigations relating to alleged or suspected violations of criminal laws with other federal and state agencies such as
- **008** (85 stmts): training, provide, guidance, strategic, assigned
    - Identify, plan, and implement Training
    - Provide training and guidance to apprentices and others as assigned
    - Plan, develop and validate training
- **020** (48 stmts): construction, specifications, contractor, building, project
    - Develop specifications and scopes-of-work for contractors
    - Coordinate with project delivery team members in the planning, design, cost engineering, construction acquisition, and environmental considerations
    - Establish detailed quality assurance requirements and conducts continuous surveillance of contractor workmanship and practices to ensure compliance wi

UMAP seed sensitivity for the pick (random_state 42 + seeds [0, 1, 2]): mean ARI 0.767, min 0.676

## kmeans: 28 of 35 runs pass the filters

### `rules-v2_kmeans_u10n15_k20`
clusters **20** | noise **0.0%** of texts (0.0% of statements) | silhouette 0.0636 | stability ARI 0.882 (min 0.8596) | largest 10.02% | median topic size 136 statements

- **000** (140 stmts): legal, criminal, investigations, enforcement, law
    - Provide direction in conducting criminal investigative functions and oversight of the law enforcement bureaus
    - Provide advice, counsel, and training to operational and administrative elements of the USCP, regarding criminal investigations, threat analysis, Firs
    - Coordinate and conduct joint investigations relating to alleged or suspected violations of criminal laws with other federal and state agencies such as
- **003** (329 stmts): care, patient, treatment, medical, therapy
    - Communicate readily with the multidisciplinary treatment team, advising the team of patient's needs and progress, exchanging discharge planning inform
    - Maintain timely and appropriate documentation of all consults, initial evaluations, progress notes, discharge notes, patient/family education, workloa
    - Provide assessment and treatment interventions to patients
- **007** (171 stmts): accounting, financial, accounts, analyze, internal
    - Maintain accounting records, prepare, analyze, and interpret financial statements and modification of systems
    - Review and analyze programs and procedures related to receiving, controlling, validating, recording, and reporting accounting transactions affecting t
    - Identify problem areas and determines actions required to improve operating program effectiveness and/or maintain the integrity of accounting records 
- **008** (141 stmts): contracting, contract, procurement, contracts, serve
    - Plan, direct, and evaluate personnel and operations within the Contracting Directorate
    - Serve as a senior authority on procurement, establishing the strategic vision and overall direction for applicable contracting
    - Determine and influence the contracting policies, strategies, and award decisions by leading the development and execution of acquisition, contracting
- **016** (87 stmts): audit, audits, auditors, agency, prepare
    - Provide strategic direction and leadership of audit, inspection, and/or evaluation scope and impact
    - Provide technical guidance to the Agency officials and staff who are involved with audits on all aspects of audit execution to ensure timely and effec
    - Serve as an expert in a wide variety of audit related activities and analyzes and interprets legislation and departmental and agency policies

### `rules-v2_kmeans_u5n15_k20`
clusters **20** | noise **0.0%** of texts (0.0% of statements) | silhouette 0.0636 | stability ARI 0.871 (min 0.8342) | largest 9.91% | median topic size 133 statements

- **000** (284 stmts): safety, health, occupational, occupational health, safety occupational
    - Manage our safety and health assessment programs, which include inspections and audits, to find and report dangerous conditions and ensure safety meas
    - Inspect or surveying workplaces, processes, products, or other systems for compliance with established safety or occupational health policies or stand
    - Inspect or survey workplaces, processes, products, or other systems for compliance with established safety and occupational health policies or standar
- **003** (327 stmts): care, patient, treatment, medical, therapy
    - Communicate readily with the multidisciplinary treatment team, advising the team of patient's needs and progress, exchanging discharge planning inform
    - Maintain timely and appropriate documentation of all consults, initial evaluations, progress notes, discharge notes, patient/family education, workloa
    - Provide assessment and treatment interventions to patients
- **007** (148 stmts): legal, criminal, investigations, enforcement, law
    - Provide direction in conducting criminal investigative functions and oversight of the law enforcement bureaus
    - Provide advice, counsel, and training to operational and administrative elements of the USCP, regarding criminal investigations, threat analysis, Firs
    - Coordinate and conduct joint investigations relating to alleged or suspected violations of criminal laws with other federal and state agencies such as
- **008** (139 stmts): contracting, procurement, contract, contracts, acquisition
    - Plan, direct, and evaluate personnel and operations within the Contracting Directorate
    - Serve as a senior authority on procurement, establishing the strategic vision and overall direction for applicable contracting
    - Determine and influence the contracting policies, strategies, and award decisions by leading the development and execution of acquisition, contracting
- **016** (114 stmts): policies, compliance, regulations, procedures, policy
    - Develop and update policies and procedures and establishes and oversees a system for regulatory compliance
    - Monitor and evaluate the implementation of rules, regulations, recommendations, corrective actions and internal controls to ensure compliance with age
    - Ensure system implementation policies, procedures, and practices comply with applicable Contracting and Acquisition rules, regulations, and policies

### `rules-v2_kmeans_u10n30_k20`
clusters **20** | noise **0.0%** of texts (0.0% of statements) | silhouette 0.0629 | stability ARI 0.8756 (min 0.8276) | largest 9.87% | median topic size 137 statements

- **000** (99 stmts): engineering, systems, technical, electrical, design
    - Perform duties in the provision of engineering designs and specifications for manufacture, modification, installation, calibration, and operational ch
    - Perform engineering studies to determine systems requirements, modifications, repairs, or specifications
    - Perform project management, planning, design, development, analysis, testing and/or related professional engineering work for industrial instruments, 
- **003** (285 stmts): safety, health, occupational, occupational health, safety occupational
    - Manage our safety and health assessment programs, which include inspections and audits, to find and report dangerous conditions and ensure safety meas
    - Inspect or surveying workplaces, processes, products, or other systems for compliance with established safety or occupational health policies or stand
    - Inspect or survey workplaces, processes, products, or other systems for compliance with established safety and occupational health policies or standar
- **007** (163 stmts): accounting, financial, accounts, analyze, internal
    - Maintain accounting records, prepare, analyze, and interpret financial statements and modification of systems
    - Review and analyze programs and procedures related to receiving, controlling, validating, recording, and reporting accounting transactions affecting t
    - Identify problem areas and determines actions required to improve operating program effectiveness and/or maintain the integrity of accounting records 
- **008** (150 stmts): contracting, contract, procurement, contracts, serve
    - Plan, direct, and evaluate personnel and operations within the Contracting Directorate
    - Serve as a senior authority on procurement, establishing the strategic vision and overall direction for applicable contracting
    - Determine and influence the contracting policies, strategies, and award decisions by leading the development and execution of acquisition, contracting
- **016** (97 stmts): audit, audits, auditors, agency, prepare
    - Provide strategic direction and leadership of audit, inspection, and/or evaluation scope and impact
    - Provide technical guidance to the Agency officials and staff who are involved with audits on all aspects of audit execution to ensure timely and effec
    - Serve as an expert in a wide variety of audit related activities and analyzes and interprets legislation and departmental and agency policies

### `rules-v2_kmeans_u10n30_k50`  ← rule pick
clusters **50** | noise **0.0%** of texts (0.0% of statements) | silhouette 0.059 | stability ARI 0.8223 (min 0.8062) | largest 4.71% | median topic size 51 statements

- **001** (40 stmts): cost, contract, cost estimates, estimates, analysis
    - Perform cost analysis or detailed analysis of all elements of cost in contractor proposals
    - Supervise and perform investigation of site conditions, preparation of drawings, and development of cost estimates for changes in contract plans and s
    - Conduct in-depth analysis of proposals to evaluate the reasonableness of proposed contract costs and prices; proposals may be sole source or competiti
- **007** (123 stmts): accounting, financial, accounts, accounting systems, analyze
    - Maintain accounting records, prepare, analyze, and interpret financial statements and modification of systems
    - Perform complex accounting analysis and reconciliations, including review of transactions, preparation of journal vouchers, and resolution of out-of-b
    - Identify problem areas and determines actions required to improve operating program effectiveness and/or maintain the integrity of accounting records 
- **017** (67 stmts): hr, human, human resources, resources, management
    - Serve as a key advisor to senior leadership, supervisors, specialists and employees on all appropriate actions offering wide range of alternatives rel
    - Serve as a HR advisor/principal assistance on a full range of civilian HR personnel matters/functions, performance management, civilian awards and a v
    - Assist in implementing NAF HR policies and directives while providing technical expertise and assistance in specialized areas such as recruitment & pl
- **040** (47 stmts): branch, strategic, goals, division, nfs
    - Provide program resource and execution guidance and oversight, as well as planning, technical direction, and personnel management for the assigned div
    - Oversee the work of all subordinates, assess performance, and establish goals and objectives aligned with the mission and vision of the command
    - Direct and coordinate the work of other team members and oversee all related administrative and logistical matters
- **047** (22 stmts): gsa, documents, vendor, payment, reporting
    - Review accounting and pay documents, travel vouchers, and vendor payments to ensure supporting documentation is proper and valid
    - Review proposals and draft moderately complex contractual documents, and with assistance, complex documents
    - Assist in preparing and certifying documents relating to leave, per diem, material purchases, tools and equipment requests, and other paperwork

### `rules-v2_kmeans_u5n30_k20`
clusters **20** | noise **0.0%** of texts (0.0% of statements) | silhouette 0.0579 | stability ARI 0.849 (min 0.8128) | largest 9.45% | median topic size 142 statements

- **000** (175 stmts): food, nutrition, section, food operations, service
    - Coordinate food service operation policies and procedures with clinical nutrition management, nursing and other services, as applicable
    - Provide administrative management and direction of the Clinical Nutrition Section
    - Direct and support the provision of nutrition therapy and food service programs by directly supervising the production manager and Nutrition Communica
- **003** (165 stmts): accounting, financial, accounts, analyze, internal
    - Maintain accounting records, prepare, analyze, and interpret financial statements and modification of systems
    - Review and analyze programs and procedures related to receiving, controlling, validating, recording, and reporting accounting transactions affecting t
    - Identify problem areas and determines actions required to improve operating program effectiveness and/or maintain the integrity of accounting records 
- **007** (148 stmts): contracting, contract, procurement, contracts, serve
    - Plan, direct, and evaluate personnel and operations within the Contracting Directorate
    - Serve as a senior authority on procurement, establishing the strategic vision and overall direction for applicable contracting
    - Determine and influence the contracting policies, strategies, and award decisions by leading the development and execution of acquisition, contracting
- **008** (141 stmts): program, programs, improvement, management, develop
    - Assist with development of strategic program plans, assess program standards and procedures, analyzes for effectiveness, recommends appropriate change
    - Implement established goals and objectives; assesses measures that evaluate performance; and makes recommendations for program improvement
    - Design, plan, and facilitate CPI events, manpower assessments, management surveys, and research projects, providing advisory services of a wide variet
- **016** (110 stmts): work, project, schedules, plan, short
    - Plan work to be accomplished including establishment of specific objectives, priorities, and preparation of schedules for completion of work
    - Plan work, plan assignments based on schedules, establish deadlines, coordinate work, and determine the number of workers needed to accomplish project
    - Plan work to be accomplished by subordinates, setting and adjusting priorities and schedules for completion

UMAP seed sensitivity for the pick (random_state 42 + seeds [0, 1, 2]): mean ARI 0.737, min 0.718
