# Sprint 5: posting-group skill tags from qualifications (step 4a check)

- Model `sentence-transformers/all-MiniLM-L6-v2`; skill texts `Name: definition` (as `src.mapping.signals`).
- **before**: every kept sentence counts for every skill; a group has S if any sentence's cosine to S >= tau.
- **after**: instruction sentences dropped (`mapping.cooc.instruction_patterns`), and each sentence counts only for its top 1 skill(s) (`max_skills_per_sentence`); a group has S if a sentence counts for S with cosine >= tau.
- Dry run only: no DB table written.
- **Settings frozen for the hand check** (2026-11-20): `mapping.cooc` settings hash `a4ec88b9d70f` (all keys except the report paths). No filter changes before the hand check.

## Counts

| item | value |
|---|---|
| postings (with statements in hierarchy_leaf_membership) | 451 |
| posting groups (identical duties + qualifications) | 451 |
| groups with more than one posting | 0 |
| sentences after splitting | 12,412 |
|   of which from a split at a missing space ('.This') | 55 |
|   period + two uppercase left joined (e.g. 'requirements.GS-09') | 3 |
| sentences split on ';' into clauses | 929 (7.5%) |
| units after the clause split | 14,808 |
| units under 3 words dropped | 2,625 (17.7%) |
| unique normalised sentences | 5,986 |
| boilerplate (in >= 10 groups): unique | 209 (3.5%) |
| boilerplate: sentence instances dropped | 4,052 of 12,183 (33.3%) |
| unique sentences embedded (after boilerplate) | 5,777 (cached qual_sentences_f75d59f3a29b66f0.npy) |
| embedded sentences over 256 tokens (truncated) | 1 (0.0%) |
| instruction filter: kept by a keep pattern | 319 |
| instruction filter: unique sentences dropped | 834 of 5,777 (14.4%); 1,235 group occurrences |
| unique sentences scored (after) | 4,943 |
| max skills per sentence (after) | 1 |
| groups with no sentence left (after) | 0 |
| sentences per group (after): min / median / max | 1 / 13 / 56 |

## Most frequent boilerplate sentences (top 25 of 209)

`groups` = posting groups containing it; `instances` = total occurrences.

| groups | instances | sentence |
|---|---|---|
| 193 | 194 | you will receive credit for all qualifying experience, including volunteer experience. |
| 147 | 147 | volunteer work helps build critical competencies, knowledge, and skills and can provide valuable training and experience that translates directly to paid employ... |
| 102 | 102 | experience refers to paid and unpaid experience, including volunteer work done through national service programs (e.g., peace corps, americorps) and other organ... |
| 75 | 75 | experience refers to paid and unpaid experience, including volunteer work done through national service programs (e.g., professional, philanthropic, religious, ... |
| 54 | 54 | reference: for more information on this qualification standard, please visit https://www.va.gov/ohrm/qualificationstandards/. |
| 50 | 50 | your resume must clearly describe your relevant experience |
| 47 | 47 | if qualifying based on education, your transcripts will be required as part of your application. |
| 45 | 45 | additional information about transcripts is in this document. |
| 39 | 39 | (b) strength of materials (stress-strain relationships) |
| 39 | 39 | (e) electrical fields and circuits |
| 38 | 38 | (c) fluid mechanics, hydraulics |
| 37 | 37 | (f) nature and properties of materials (relating particle and aggregate structure to properties) |
| 37 | 37 | united states citizenship: non-citizens may only be appointed when it is not possible to recruit qualified citizens in accordance with va policy. |
| 36 | 36 | and (g) any other comparable area of fundamental engineering science or physics, such as optics, heat transfer, soil mechanics, or electronics. |
| 35 | 35 | ordinarily there should be either an established plan of intensive training to develop professional engineering competence, or several years of prior profession... |
| 33 | 33 | english language proficiency. |
| 33 | 33 | or (2) include differential and integral calculus and courses (more advanced than first-year physics and chemistry) in five of the following seven areas of engi... |
| 33 | 33 | the 24 hours may include up to 6 hours of credit in business law. |
| 32 | 32 | community, student, social). |
| 32 | 32 | the adequacy of such background must be demonstrated by one of the following: |
| 32 | 32 | who may apply: only applicants who meet one of the employment authority categories below are eligible to apply for this job. |
| 32 | 32 | you will be asked to identify which category or categories you meet, and to provide documents which prove you meet the category or categories you selected. |
| 31 | 31 | additional qualification information can be found from the following office of personnel management website: |
| 29 | 29 | you must clearly identify the duties and responsibilities in each position held and the total number of hours per week. |
| 28 | 28 | see proof of eligibility for an extensive list of document requirements for all employment authorities. |

## Instruction filter

Regexes, case-insensitive, on the normalised post-boilerplate sentences. `sentences matched` counts unique sentences (one can match several patterns); `dropped (first match)` attributes each to the first pattern it matches. A sentence that also matches a keep pattern (`mapping.cooc.instruction_keep_patterns`: `specialized experience`) is kept. Examples: 3 random dropped sentences (seed), original spelling, truncated to 180 characters.

| pattern | sentences matched | dropped (first match) | kept by keep pattern | occurrences in groups (dropped) | 3 dropped examples |
|---|---|---|---|---|---|
| `:\s*$` | 391 | 320 | 71 | 438 | Basic Education Requirement for Architect (0808): • MINIMUM QUALIFICATIONS, GS-1102-11: • The following provisions apply to employees who do not meet all the qualification requirements: |
| `\byou must\b` | 305 | 171 | 89 | 286 | Basic Requirement: You must provide supporting documentation in your application to show you meet the basic requirement below. • To qualify based on education for this grade level you must have successfully completed a Ph.D. or equivalent doctoral degree or 3 full years of progressively higher-level graduate • You must meet all qualification and eligibility requirements for the position by the closing date of the announcement. |
| `\byour resume\b` | 178 | 60 | 86 | 101 | PROFESSIONAL/TECHNICAL QUALIFICATIONS (TQs): Your resume should demonstrate accomplishments that would satisfy the technical qualifications. • To ensure full credit for your work experience, please indicate dates of employment by month/year, and indicate number of hours worked per week, on your resume. • Your resume should demonstrate that you possess these elements and screen out. |
| `\bquestions about\b` | 4 | 4 | 0 | 9 | Questions about physical demands or environmental factors may be addressed at the time of evaluation or examination • Questions about physical demands or environmental factors may be addressed at the time of evaluation or examination. • Questions about physical demands or environmental factors may be addressed at the time of examination. |
| `\bwill be evaluated\b` | 13 | 8 | 0 | 10 | Applicants will be evaluated to determine if they meet the minimum qualification requirements and on the extent to which their application shows possession of the following knowled • As a condition of employment for accepting this position, you will be required to serve a 1- year probationary period during which your fitness and whether your continued employmen • If you are eligible for the noncompetitive list, you will be evaluated on basic and/or minimum qualifications, as applicable. |
| `\bapplicants\b` | 322 | 215 | 72 | 315 | Applicants who have previously been employed in a Federal law enforcement officer position covered by 5 U.S.C. 8336(c) or 5 U.S.C. 84l2(d) are not restricted from applying. • Knowledge of human resources administration, including such functions as the ability to interview and select qualified applicants, monitor and evaluate performance, and maintain ef • This requires that applicants not exceed the maximum age for entry. |
| `\bclick\b` | 11 | 10 | 0 | 16 | Click here for more information on who must submit documentation at the time of application and what documentation is acceptable: Transcripts and Certificatins. • Click on the following link to view occupational requirements for this position. • Click the following link to view occupational requirements for the General Engineer position: https://www.opm.gov/policy-data-oversight/classification-qualifications/general-schedu |
| `\bsubmit(ted\|ting)?\b` | 87 | 43 | 1 | 56 | A transcript must be submitted with your application if you are basing all or part of your qualifications on education. • SES CDP graduates must submit a two-page resume and a copy of their CDP program certification with their package. • The date your application is last submitted will be used to determine whether you meet the cut-off criteria. |
| `\bbe clear and specific\b` | 3 | 3 | 0 | 4 | Be clear and specific when describing your work history since Human Resources cannot make assumptions regarding your experience. • In describing your experience, please be clear and specific. • NOTE: IN DESCRIBING YOUR EXPERIENCE, PLEASE BE CLEAR AND SPECIFIC. |

Kept by a keep pattern: 319. Examples: AT THE GS-11 LEVEL: In addition to meeting the basic requirements, applicants must possess one year of specialized experience equivalent to at least the GS-9 grade level (in the fe • One year of specialized experience equivalent to the NH-03/GS-13 grade level in the Federal service which includes work that involves: • Specialized Experience: To be eligible at the GS-13 level, you must have at least one full year of specialized experience equivalent to the GS-12 level in federal service that incl • You must meet the "Individual Occupational Requirements" listed above and the "Specialized Experience" to qualify for Safety Engineer, as described below. • Your resume must demonstrate at least one year of specialized experience at or equivalent to the GS-14 grade level or pay band in the Federal service or equivalent experience in th

### Dropped sentences longer than 25 words (189; showing the longest 40)

| pattern | words | sentence |
|---|---|---|
| `\byou must\b` | 80 | To qualify based on education for this grade level you must have successfully completed a Ph.D. or equivalent doctoral degree or 3 full years of progressively higher-level graduate education leading to such a degree in a field which demonstrates the knowledge, skills, and abilities necessary to perform the work of the position, such as advanced level (Ph.D., etc.) degree in accounting, business administration (DBA, etc.) with a concentration in accounting, etc. (Note: You must attach a copy of your transcripts.) |
| `\bapplicants\b` | 79 | Professional registration or licensure -- Current registration as an Engineer Intern (EI), Engineer in Training (EIT)1 , or licensure as a Professional Engineer (PE) by any State, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\bapplicants\b` | 78 | Professional Registration or Licensure -- Current registration as an Engineer Intern (EI), Engineer in Training (EIT), or licensure as a Professional Engineer (PE) by any State, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\bapplicants\b` | 78 | Professional registration or licensure -- Current registration as an Engineer Intern (EI), Engineer in Training (EIT)1, or licensure as a Professional Engineer (PE) by any State, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\bapplicants\b` | 77 | Professional Registration or Licensure -- Current registration as an Engineer Intern (EI),Engineer in Training (EIT), or licensure as a Professional Engineer (PE) by any State, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\bapplicants\b` | 76 | Basic Contracting Requirement: A.) A baccalaureate degree from an accredited educational institution authorized to grant baccalaureate degrees OR B.) a current civilian employee in DoD or member of the Armed Forces, who occupied an 1102 position, contracting officer position, or comparable military contracting position with authority to award or administer contracts above the simplified acquisition threshold on or before September 30, 2000 are excluded from the requirements of "A" above.*Applicants MUST provide copies of official transcripts. |
| `\byou must\b` | 69 | GS-07 Dietitian (Clinical) (Entry Level Developmental) - No additional requirements beyond the basic requirements.GS-09 Dietitian (Clinical) (Developmental) - Experience/Education Requirement: In addition to meeting the basic requirements, to qualify for the GS-09 you must have at least 1 year of experience equivalent to the next lower grade level (GS-7) OR a master's degree from a regionally accredited university or college in the field of dietetics or closely related field. |
| `\bapplicants\b` | 67 | (EI), Engineer in Training (EIT)1, or licensure as a Professional Engineer (PE) by any state, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\byou must\b` | 62 | Written Test -- Evidence of having successfully passed the Fundamentals of Engineering (FE)2 examination or any other written test required for professional, In addition to meeting the basic requirement above, to qualify for this position you must also meet the qualification requirements listed below: registration by an engineering licensure board in the various States, the District of Columbia, Guam, and Puerto Rico. |
| `:\s*$` | 59 | (Applicants pending the completion of educational requirements may be referred and tentatively selected but may not be hired until the education requirements are met.) Must be a graduate of a school of professional nursing approved by the appropriate accrediting agency and accredited by one of the following accrediting bodies at the time the program was completed by the applicant: |
| `\byou must\b` | 56 | GS-09 Dietitian (Clinical) (Developmental) - Experience/Education Requirement: In addition to meeting the basic requirements, to qualify for the GS-09 you must have at least 1 year of experience equivalent to the next lower grade level (GS-7) OR a master's degree from a regionally accredited university or college in the field of dietetics or closely related field. |
| `\bapplicants\b` | 55 | (2) Grade-Point Average (G.P.A.) - Applicants must have a grade-point average of either (a) 3.0 or higher out of a possible 4.0 ("B" or better) as recorded on your official transcript, or as computed based on 4 years of education, or as computed based on courses completed during the final 2 years of the curriculum |
| `\bapplicants\b` | 55 | Bar Membership: Applicants must currently be a member in good standing (as defined by the pertinent bar) of the bar of the highest court of a State, U.S. territory, the District of Columbia, or Commonwealth of Puerto Rico. As noted below, proof of such membership and good standing must be submitted with your application materials. |
| `\bsubmit(ted\|ting)?\b` | 55 | If you are currently serving under a career Senior Executive Service appointment, are eligible for reinstatement into the Senior Executive Service, or have completed a Senior Executive Service Candidate Development Program (SES CDP) approved by OPM, you only need to submit a two-page resume and personnel action showing you have held a career SES position. |
| `\bapplicants\b` | 55 | Professional registration-Current registration as a professional engineer by any State, District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\byou must\b` | 54 | Although a specific length of time and experience is not required for most blue-collar positions, you must meet any screen-out element listed and show through experience and training that you possess the quality level of knowledge and skill necessary to perform the duties of the position at the level for which you are applying. |
| `\byou must\b` | 54 | Although a specific length of time and experience is not required for most blue-collar positions, you must meet any screen-out element listed, and show through experience and training that you possess the quality level of knowledge and skill necessary to perform the duties of the position at the level for which you are applying. |
| `\byou must\b` | 54 | You must have 5 years of broad, professional legal experience in matters that demonstrate a thorough and wide knowledge of basic principles in the legal profession and (a) outstanding technical competence in the original successful solution of unusual and complex problems or (b) ability in the planning, direction, or coordination of a legal problem. |
| `\byou must\b` | 53 | Note: If you are a member of the SES or have been certified through successful participation in an OPM approved SES Candidate Development Program (SESCDP), or have SES reinstatement eligibility, you must attach proof (e.g., SF-50, Certification by OPM's SES Qualifications Review Board (QRB)) of your eligibility for noncompetitive appointment to the SES. |
| `\byou must\b` | 52 | Is an active member in good standing in the Bar of a State, Territory of the United States, the District of Columbia, or Commonwealth of Puerto Rico. You must be a member in good standing of a state, territory of the United States, District of Columbia, or Commonwealth of Puerto Rico bar. |
| `\bapplicants\b` | 51 | Applicants for the GS-9 grade level must possess at least one full year of experience (equivalent to at least the GS-7 level in the Federal Service) serving in a position that supports contracting officers for all aspects of contracting transactions from initiation to recommendation of award for off-the-shelf items or services |
| `:\s*$` | 51 | If you do not meet the residency requirement and you have been physically located in a foreign location for more than two of the last five years, you may request an exception to determine if you are eligible for a residency waiver by meeting one or more of the following conditions: |
| `\bapplicants\b` | 51 | Note: Applicants who hold the RDN credential have met the education requirement (e.g. bachelor's degree or higher) of CDR, as such this occupation is considered professional and scientific with a positive education requirement and the procedures in Part I, Chapter 4 of this Handbook will be followed when applying Veteran's preference. |
| `\bapplicants\b` | 49 | For current Federal Employees within General Schedule Pay Plans- Federal Time-In-Grade (TIG) Requirement for General Schedule (GS) Positions: Applicants must have served at least 52 weeks at the GS-11 or higher grade (or equivalent in an alternate pay system) within the Federal Civil Service to be considered for referral. |
| `:\s*$` | 49 | Grade Determinations: GS-12 Supervisory Dietitian (Food Operations) Experience Requirement: In addition to meeting the basic requirements, to qualify for the GS-12 you must possess at least 1 year of experience as an RDN/RD equivalent to the next lower grade level (GS-11) which demonstrates the following Knowledge, Skills and Abilities: |
| `:\s*$` | 49 | GS-11 Dietitian (Clinical) (Full Performance Level) - Experience Requirement: In addition to meeting the basic requirements, to qualify for the GS-11 up must possess at least 1 year of experience as an RDN/RD equivalent to the next lower grade level (GS-09) which demonstrates the following Knowledge, Skills and Abilities: |
| `:\s*$` | 49 | GS-11 Dietitian (Clinical) (Full Performance Level) - Experience Requirement: In addition to meeting the basic requirements, to qualify for the GS-11 you must possess at least 1 year of experience as an RDN/RD equivalent to the next lower grade level (GS-09) which demonstrates the following Knowledge, Skills and Abilities: |
| `\byou must\b` | 49 | If you are currently employed as an attorney by the Federal government you must have completed one year at the next lower grade level within 30 days of the closing date of the announcement, or previously served at the same or higher grade level as the position being filled. |
| `\bsubmit(ted\|ting)?\b` | 48 | In an effort to streamline our hiring process, SI employees whose current position of record is in the same job series (343) and who are in a (Federal competitive or excepted service appointment) as this advertised position, are not required to submit a transcript with your application package. |
| `:\s*$` | 47 | As a condition of employment for accepting this position, you may be required to serve a 2-year trial period during which we will evaluate your fitness and whether your continued employment advances the public interest. In determining if your employment advances the public interest, we may consider: |
| `\bapplicants\b` | 47 | To meet the screen out element, applicants should document experience or show the ability to do the following: Installing, repairing, modifying, troubleshooting, loading and testing new and existing electrical lines, circuits, systems, fixtures and controls and working with energized lines and distribution systems up to 12,470 volts. |
| `\byou must\b` | 46 | Current or former FEMA Reservists/Disaster Assistance Employee (DAE): To accurately credit your experience from intermittent positions and Reservist Deployments, you must list the dates (from MM/DD/YY to MM/DD/YY) of each deployment, along with the job title and specific duties you were responsible for during each deployment. |
| `\bsubmit(ted\|ting)?\b` | 46 | GS-12 Experience, Education, AND Licensure (Submitted): In addition to the Basic Requirements, a Physical Therapist at the full performance GS-12 level MUST be licensed AND possess at least one (1) year of experience equivalent to the GS-11 grade level directly related to the position being filled. |
| `\bapplicants\b` | 46 | Interested applicants must possess a J.D., or equivalent, degree, be duly licensed and authorized to practice as an attorney under the laws of any State, territory of the United States, or the District of Columbia, and be an active member of the bar in good standing. |
| `\byou must\b` | 46 | To qualify based on education, you must have completed one of the following types of education in a related field (e.g., Information Technology, Computer Science, Data Analytics/Management, Computer Programming, or Computer/Software Engineering.): one (1) full year of progressively higher-level graduate education leading to such a degree |
| `\byou must\b` | 44 | In addition to describing duties performed, you must provide your job title (including series and grade if a federal position), start and end dates of each period of employment (from MM/DD/YY to MM/DD/YY), and the number of hours worked per week if part time. |
| `\byou must\b` | 44 | To accurately credit your experience from intermittent positions and Reservist Deployments, you must list the dates (from MM/DD/YY to MM/DD/YY) of deployments that are relevant to your qualifying experience, along with the job title and specific duties you were responsible for during each deployment. |
| `\byour resume\b` | 43 | Note about the information provided in your resume and supporting documentation: Your experience (paid and unpaid), education, awards, training and self-development will be evaluated as it relates to the position based upon the information provided in your resume/application and any other supporting documents. |
| `\byou must\b` | 43 | To qualify at the GS-11, you must possess one year of specialize experience equivalent in difficulty and complexity to at least the GS-09 level in federal service having demonstrated experience assisting with electrical engineering work related to construction or installation of electrical systems |
| `\bapplicants\b` | 42 | Background Investigation: U.S. Customs and Border Protection (CBP) is a federal law enforcement agency that requires all applicants to undergo a thorough background investigation prior to employment in order to promote the agency's core values of vigilance, service to country, and integrity. |

**Residual loss (manual review, 2026-11-20):** about 3 of the 40 longest dropped units contain skill content (an electrical screen-out element, a contracting-support experience requirement, a legal experience requirement). The rest are eligibility requirements (degrees, GPA, licensure, bar membership, time in grade, residency) or application instructions. No extra keep patterns were added.

## Tags per posting group, before vs after

| tau | min / median / max (before) | min / median / max (after) | mean (before) | mean (after) | 0 tags (before) | 0 tags (after) | > 80% (before / after) | never tagged (before) | never tagged (after) |
|---|---|---|---|---|---|---|---|---|---|
| 0.35 | 0 / 10 / 31 | 0 / 4 / 13 | 10.6 | 4.0 | 14 (3.1%) | 20 (4.4%) | none / none | none | none |
| 0.40 | 0 / 5 / 20 | 0 / 2 / 12 | 5.9 | 2.9 | 50 (11.1%) | 56 (12.4%) | none / none | none | none |
| 0.45 | 0 / 2 / 15 | 0 / 1 / 12 | 2.9 | 1.8 | 121 (26.8%) | 128 (28.4%) | none / none | none | Reading Comprehension, Active Learning |
| 0.50 | 0 / 0 / 13 | 0 / 0 / 9 | 1.3 | 0.9 | 230 (51.0%) | 235 (52.1%) | none / none | Reading Comprehension, Active Learning, Persuasion | Reading Comprehension, Science, Critical Thinking, Active Learning, Persuasion |

## Skill prevalence (share of posting groups tagged), before vs after

Sorted by `after` at tau 0.35. **Bold !** = more than 80% of groups.

| skill | 0.35 before | 0.35 after | 0.40 before | 0.40 after | 0.45 before | 0.45 after | 0.50 before | 0.50 after |
|---|---|---|---|---|---|---|---|---|
| Management of Personnel Resources | 66.7% | 45.9% | 45.0% | 33.5% | 24.2% | 22.6% | 12.0% | 10.9% |
| Equipment Selection | 71.4% | 42.8% | 47.2% | 27.3% | 22.2% | 16.4% | 5.5% | 4.9% |
| Operations Analysis | 67.0% | 31.0% | 41.5% | 22.8% | 19.3% | 11.5% | 7.1% | 5.3% |
| Systems Analysis | 60.3% | 22.8% | 38.4% | 16.0% | 16.9% | 8.2% | 7.1% | 4.0% |
| Service Orientation | 34.6% | 20.2% | 14.4% | 11.5% | 4.0% | 3.5% | 0.9% | 0.9% |
| Complex Problem Solving | 44.3% | 16.9% | 25.1% | 14.9% | 14.4% | 11.3% | 7.8% | 6.9% |
| Instructing | 44.3% | 16.2% | 23.7% | 11.8% | 13.7% | 8.9% | 4.7% | 4.2% |
| Quality Control Analysis | 42.6% | 16.2% | 26.2% | 12.2% | 12.9% | 6.2% | 4.7% | 2.9% |
| Operations Monitoring | 48.3% | 14.6% | 25.3% | 11.8% | 15.1% | 7.3% | 7.8% | 4.4% |
| Monitoring | 42.4% | 13.3% | 27.5% | 10.9% | 12.9% | 6.9% | 3.5% | 2.0% |
| Installation | 37.5% | 12.6% | 20.8% | 10.4% | 10.6% | 6.9% | 6.4% | 5.1% |
| Coordination | 35.5% | 12.0% | 21.7% | 9.3% | 9.5% | 7.3% | 4.2% | 3.1% |
| Management of Financial Resources | 23.9% | 12.0% | 13.3% | 7.3% | 6.0% | 5.1% | 3.5% | 3.3% |
| Management of Material Resources | 43.2% | 11.3% | 19.5% | 7.5% | 7.5% | 3.5% | 2.4% | 0.9% |
| Learning Strategies | 32.8% | 10.9% | 16.2% | 6.4% | 5.5% | 3.5% | 2.2% | 2.2% |
| Writing | 19.7% | 10.2% | 13.7% | 9.1% | 10.2% | 8.0% | 8.0% | 6.7% |
| Negotiation | 19.5% | 10.2% | 13.3% | 8.6% | 8.2% | 7.1% | 4.0% | 4.0% |
| Troubleshooting | 26.8% | 8.6% | 12.6% | 7.8% | 7.1% | 5.8% | 4.0% | 3.8% |
| Systems Evaluation | 37.0% | 8.4% | 21.3% | 6.4% | 8.0% | 5.1% | 4.2% | 3.5% |
| Time Management | 17.5% | 8.4% | 5.8% | 4.0% | 3.5% | 2.4% | 0.7% | 0.7% |
| Speaking | 20.8% | 8.2% | 15.3% | 6.9% | 10.2% | 4.4% | 7.5% | 3.5% |
| Equipment Maintenance | 34.4% | 6.7% | 20.0% | 5.1% | 10.6% | 4.7% | 5.3% | 3.3% |
| Programming | 16.2% | 6.7% | 8.9% | 4.9% | 4.0% | 3.1% | 1.3% | 0.9% |
| Judgment and Decision Making | 17.7% | 6.0% | 6.9% | 3.8% | 3.5% | 2.0% | 1.1% | 1.1% |
| Repairing | 24.8% | 4.9% | 14.6% | 4.9% | 6.2% | 3.8% | 3.3% | 2.4% |
| Technology Design | 30.8% | 4.4% | 12.9% | 2.9% | 6.2% | 1.8% | 2.2% | 0.9% |
| Social Perceptiveness | 11.3% | 4.2% | 6.7% | 4.0% | 2.0% | 0.4% | 0.7% | 0.4% |
| Operation and Control | 29.3% | 3.3% | 14.0% | 2.4% | 5.5% | 1.8% | 1.1% | 0.4% |
| Science | 10.2% | 2.2% | 3.3% | 1.1% | 1.6% | 0.4% | 0.4% | 0.0% |
| Reading Comprehension | 15.3% | 2.0% | 3.3% | 0.7% | 0.4% | 0.0% | 0.0% | 0.0% |
| Critical Thinking | 12.9% | 2.0% | 3.5% | 0.9% | 0.9% | 0.4% | 0.4% | 0.0% |
| Mathematics | 5.8% | 1.6% | 2.9% | 0.9% | 2.0% | 0.7% | 1.3% | 0.2% |
| Active Learning | 7.5% | 0.7% | 0.9% | 0.2% | 0.2% | 0.0% | 0.0% | 0.0% |
| Active Listening | 2.2% | 0.7% | 0.4% | 0.2% | 0.4% | 0.2% | 0.2% | 0.2% |
| Persuasion | 5.8% | 0.4% | 2.7% | 0.2% | 0.2% | 0.2% | 0.0% | 0.0% |

## Lowest max cosine over all groups (skills that are hard to tag)

Under `after`, a skill counts only where it is a sentence's top skill. Never a top skill: none.

| skill | max cosine (before) | max counted cosine (after) |
|---|---|---|
| Active Learning | 0.457 | 0.408 |
| Persuasion | 0.469 | 0.469 |
| Reading Comprehension | 0.488 | 0.442 |
| Science | 0.513 | 0.486 |
| Service Orientation | 0.543 | 0.543 |
| Operation and Control | 0.549 | 0.549 |
| Social Perceptiveness | 0.576 | 0.576 |
| Coordination | 0.577 | 0.577 |
| Programming | 0.581 | 0.581 |
| Mathematics | 0.585 | 0.585 |

## Hand-check sample (after, tau 0.40)

- `reports/sprint5_posting_skills_sample.csv`: 20 groups (seed 42), at most 3 tagged skills per group (random, same seed) plus the 2 highest-cosine untagged skills that some sentence counts for.
- Rows: 79 (41 tagged, 38 untagged). Tagged rows before the cap: 53. Groups with fewer than 2 untagged candidates: 2.
