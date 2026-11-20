# Sprint 5: posting-group skill tags from qualifications (step 4a check)

- Model `sentence-transformers/all-MiniLM-L6-v2`; skill texts `Name: definition` (as `src.mapping.signals`).
- **before**: every kept sentence counts for every skill; a group has S if any sentence's cosine to S >= tau.
- **after**: headings dropped (`mapping.cooc.heading_patterns`, never rescued by a keep pattern) and instruction sentences dropped (`mapping.cooc.instruction_patterns`), and each sentence counts only for its top 1 skill(s) (`max_skills_per_sentence`); a group has S if a sentence counts for S with cosine >= tau.
- Dry run only: no DB table written.
- **Settings frozen** after this run: `mapping.cooc` settings hash `1d7ee7122f0c` (all keys except the `*_report` paths). No filter changes before the hand check.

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
| units under 6 words dropped | 3,705 (25.0%) |
|   of which newly dropped (3-5 words) | 1,080 instances; 436 unique, 413 of them in < 10 groups (would have reached the scorer) |
| unique normalised sentences | 5,550 |
| boilerplate (in >= 10 groups): unique | 186 (3.4%) |
| boilerplate: sentence instances dropped | 3,609 of 11,103 (32.5%) |
| unique sentences embedded (after boilerplate) | 5,364 (encoded 5,364 -> qual_sentences_c395e7b935e657e1.npy) |
| embedded sentences over 256 tokens (truncated) | 1 (0.0%) |
| instruction filter: kept by a keep pattern | 261 |
| instruction filter: unique sentences dropped | 1,077 of 5,364 (20.1%); 1,621 group occurrences |
| unique sentences scored (after) | 4,287 |
| max skills per sentence (after) | 1 |
| groups with no sentence left (after) | 0 |
| sentences per group (after): min / median / max | 1 / 11 / 46 |

## Units newly dropped by min_words (3-5 words)

436 unique units (1,080 instances). 413 of them are in fewer than 10 groups, so they would not have been boilerplate; 20 random examples of those (seed), original spelling:

| words | unit |
|---|---|
| 3 | Accounting Series 0510 |
| 4 | accuracy in all computations |
| 4 | and utilizing testing equipment. |
| 5 | Basic Requirement for an Engineer |
| 5 | Basic Requirement for Engineering Series: |
| 3 | both eyes required |
| 5 | Combination of Education and Experience: |
| 4 | conducting interviews and interrogations |
| 5 | Current USPS-OIG 1811 career employee |
| 3 | Customer Service (Clerical/Technical) |
| 3 | Education and Experience: |
| 4 | Experience leading teams. Self-motivated. |
| 3 | Highly Qualifying Criteria |
| 4 | Information Technology Customer Support |
| 3 | Loss of Credential. |
| 3 | Minimum Qualification Requirements: |
| 5 | Minimum Qualifications Requirements for GS-11: |
| 5 | Professional Engineering 0800 Positions: https://www.opm.gov/policy-data-oversight/classification-qualifications/general-schedule-qualification-standards/0800/files/all-professional-engineering-positions-0800.pdf |
| 4 | Selective Placement Factor (SPF) |
| 5 | SPECIALIZED EXPERIENCE REQUIREMENTS FOR GS-12: |

## Most frequent boilerplate sentences (top 25 of 186)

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
| 37 | 37 | (f) nature and properties of materials (relating particle and aggregate structure to properties) |
| 37 | 37 | united states citizenship: non-citizens may only be appointed when it is not possible to recruit qualified citizens in accordance with va policy. |
| 36 | 36 | and (g) any other comparable area of fundamental engineering science or physics, such as optics, heat transfer, soil mechanics, or electronics. |
| 35 | 35 | ordinarily there should be either an established plan of intensive training to develop professional engineering competence, or several years of prior profession... |
| 33 | 33 | or (2) include differential and integral calculus and courses (more advanced than first-year physics and chemistry) in five of the following seven areas of engi... |
| 33 | 33 | the 24 hours may include up to 6 hours of credit in business law. |
| 32 | 32 | the adequacy of such background must be demonstrated by one of the following: |
| 32 | 32 | who may apply: only applicants who meet one of the employment authority categories below are eligible to apply for this job. |
| 32 | 32 | you will be asked to identify which category or categories you meet, and to provide documents which prove you meet the category or categories you selected. |
| 31 | 31 | additional qualification information can be found from the following office of personnel management website: |
| 29 | 29 | you must clearly identify the duties and responsibilities in each position held and the total number of hours per week. |
| 28 | 28 | see proof of eligibility for an extensive list of document requirements for all employment authorities. |
| 27 | 27 | part-time or unpaid experience: credit will be given for appropriate unpaid and or part-time work. |
| 27 | 27 | volunteer work experience: refers to paid and unpaid experience, including volunteer work done through national service programs (i.e., peace corps, americorps)... |
| 27 | 28 | volunteer work helps build critical competencies, knowledge and skills that can provide valuable training and experience that translates directly to paid employ... |
| 26 | 26 | twenty-four semester hours in accounting or auditing courses of appropriate type and quality. |

## Instruction filter

Regexes, case-insensitive, on the normalised post-boilerplate sentences. `sentences matched` counts unique sentences (one can match several patterns); `dropped (first match)` attributes each to the first pattern it matches. A sentence that also matches a keep pattern (`mapping.cooc.instruction_keep_patterns`: `specialized experience`) is kept. Examples: 3 random dropped sentences (seed), original spelling, truncated to 180 characters.

| pattern | keep can override | sentences matched | dropped (first match) | kept by keep pattern | occurrences in groups (dropped) | 3 dropped examples |
|---|---|---|---|---|---|---|
| `:\s*$` | no | 302 | 302 | 0 | 412 | In addition to meeting specialized experience, individuals must meet proficiency levels in each of the following competencies: • In addition to the experience or education above, candidates must demonstrate the following KSAs: • Some examples of qualifying experience are: |
| `\byou must\b` | yes | 305 | 171 | 89 | 286 | (Note: You must include a copy of your current non expired (not just the initial Registration) Professional Engineer or Architect License/Registration with your application package • If a performance appraisal is not available, you must submit a written statement stating the reason it is not available. • You must meet ALL of the minimum qualifications listed below. |
| `\byour resume\b` | yes | 178 | 60 | 86 | 101 | If you have volunteered your service through a National Service program (e.g., Peace Corps, Americorps), we encourage you to apply and include this experience on your resume. • Your resume must clearly describe your relevant experience. • YOUR RESUME OR SSA-45 MUST INCLUDE YOUR OFFICIAL DUTY STATION AND YOUR COMPONENT (DC-LEVEL DOWN TO OFFICE-LEVEL) OR YOU MAY BE FOUND INELIGIBLE. |
| `\bquestions about\b` | yes | 4 | 4 | 0 | 9 | Questions about physical demands or environmental factors may be addressed at the time of evaluation or examination • Questions about physical demands or environmental factors may be addressed at the time of evaluation or examination. • Questions about physical demands or environmental factors may be addressed at the time of examination. |
| `\bwill be evaluated\b` | yes | 13 | 8 | 0 | 10 | Applicants will be evaluated on their ability to perform the duties of the position rather than the length of experience. • If you are eligible for the noncompetitive list, you will be evaluated on basic and/or minimum qualifications, as applicable. • Refer to "How you will be Evaluated" section of this announcement. |
| `\bapplicants\b` | yes | 322 | 215 | 72 | 315 | Applicants must meet eligibility requirements including time-in-grade (General Schedule (GS) positions only), time-after-competitive appointment, minimum qualifications, and any ot • Registration All applicants must hold the RDN credential from the Commission on Dietetic Registration (CDR) the credentialing agency of the Academy of Nutrition and Dietetics. • To qualify for this position, applicants must meet all requirements within 30 days of the closing date of this announcement. |
| `\bclick\b` | yes | 11 | 10 | 0 | 16 | Click here for more information on who must submit documentation at the time of application and what documentation is acceptable: Transcripts and Certificatins. • Click the following link to view occupational requirements for the General Engineer position: https://www.opm.gov/policy-data-oversight/classification-qualifications/general-schedu • Click the link to view requirements |
| `\bsubmit(ted\|ting)?\b` | yes | 86 | 42 | 1 | 55 | A certificate as a Certified Internal Auditor or a Certified Public Accountant, obtained through written examination (proof of certification must be submitted with application) • The date your application is last submitted will be used to determine whether you meet the cut-off criteria. • This position requires you to submit a Public Financial Disclosure Report (OGE 278) within 30 days upon entry, and annually thereafter in accordance with Federal ethics guidelines. |
| `\bbe clear and specific\b` | yes | 3 | 3 | 0 | 4 | Be clear and specific when describing your work history since Human Resources cannot make assumptions regarding your experience. • In describing your experience, please be clear and specific. • NOTE: IN DESCRIBING YOUR EXPERIENCE, PLEASE BE CLEAR AND SPECIFIC. |
| `\bseries,?\s*\d{4}\b` | yes | 7 | 5 | 0 | 5 | Individual Occupational Requirement (IOR) Requirement: An IOR is a basic requirement that must be met in order to qualify for the Safety and Occupational Health Management Series 0 • Once hired, if the incumbent has not attended, he/she must A TIEND THE FIRST AVAILABLE United States Army Apprentice Special Agent Course (ASAC), or Federal Law Enforcement Trainin • Safety and Occupational Health Management Series 0018 |
| `\bsubject to\b` | yes | 43 | 40 | 0 | 48 | are subject to immediate call to active duty in mobilization to meet a national emergency. • Working Conditions - Subject to danger of shock, cuts and bruises. • You will be subject to a one-year probationary period for all newly appointed Senior National Intelligence Service (SNIS) effective from the date on which you are appointed. |
| `\btour of duty\b` | yes | 0 | 0 | 0 | 0 |  |
| `\bnights, weekends\b` | yes | 1 | 0 | 0 | 0 |  |
| `\bmay have been gained\b` | yes | 5 | 4 | 0 | 7 | (Note: Acceptable experience may have been gained through geological field or laboratory work that provided a means of obtaining professional knowledge of the theory and applicatio • Such experience may have been gained in administrative, professional, technical, investigative, or other responsible work. • The experience may have been gained in either the public, private sector or volunteer service. |
| `\bvolunteer` | yes | 29 | 26 | 0 | 65 | National Service Experience (i.e., volunteer experience): Experience refers to paid and unpaid experience, including volunteer work done through National Service programs (e.g., Pe • National Service Experience (i.e., volunteer experience): Experience refers to paid and unpaid experience, including volunteer work done through National Service programs (e.g., Pe • Working as a contractor, intern, consultant or volunteer supporting the U.S. government |
| `\bi have a\b` | yes | 1 | 0 | 1 | 0 |  |
| `\bcombination of\b` | yes | 88 | 68 | 12 | 107 | A Combination of Education and experience - at least 4 years of experience in accounting, or an equivalent combination of accounting experience, college-level education, and traini • Combination of Experience and Education: Combinations of successfully completed graduate-level education and experience may be used to meet total qualification requirements. • EDUCATION: 2 years of progressively higher-level graduate education leading to a master's degree or master's or equivalent graduate degree or LLB or JB related to the position OR a |
| `\bcertification` | yes | 85 | 72 | 0 | 98 | A certificate as a Certified Public Accountant or a Certified Internal Auditor, obtained through written examination (provide certification) • May qualify based on being covered by the Grandfathering Provision as described in the VA Qualification Standard for this occupation (only applicable to current VHA employees who a • NOTE: Grandfathering Provision - All persons currently employed in VHA in 0610 series and an APN (NP) assignment that are also performing the duties as described in the qualificati |
| `\blicense` | yes | 66 | 47 | 0 | 83 | A PT who fails to maintain the required license must be removed from the occupation, which may result in termination of employment. • Journeyman Electrical license or equivalent: Electricians at this level will possess a current Journeyman Electrical license or equivalent with a minimum of six years of trade expe • Loss of Licensure or Credential: A PT who fails to maintain the required license must be removed from the occupation, which may result in termination of employment. |

Kept by a keep pattern: 261. Examples: AT THE GS-9 LEVEL: In addition to meeting the Basic Requirements above, applicants must possess one year of specialized experience equivalent to at least the GS-7 grade level (in t • Have a combination of graduate level education in excess of one year of full-time graduate-level study creditable at the school I attended, and specialized experience as described  • In addition to the Basic Requirements for this position, your resume must also demonstrate at least one year of specialized experience at or equivalent to the GS-12 grade level or  • In order to qualify, you must meet the specialized experience requirements described in the Office of Personnel Management (OPM) Qualification Standards for General Schedule Positi • Your resume must demonstrate at least one year of specialized experience equivalent to the next lower pay band NT-03 or grade level (GS-9/10 equivalent) in the federal service or e

### Dropped sentences longer than 25 words (332; showing the longest 40)

| pattern | words | sentence |
|---|---|---|
| `\bcertification` | 179 | For employees who do not meet all the basic requirements required in this standard, but who met the qualifications applicable to the position at the time they were appointed to it, the following provisions apply:(1) Employees grandfathered into the GS-0633 occupational series as PTs may be reassigned, promoted up to and including the full performance (journey) level, or changed to lower grade within the occupation.(2) PTs who are appointed on a temporary basis prior to the effective date of this qualification standard may not have their temporary appointment extended or be reappointed on a temporary or permanent basis until they fully meet the basic requirements of this standard.(3) PTs initially grandfathered into this occupation, who subsequently obtain additional education and/or licensure/certification/registration, meet all the basic requirements of this qualification standard and must maintain the required credentials as a condition of employment in the occupation.(4) If PTs who are grandfathered under this provision leave the occupation, the employee loses protected status and must meet the full VA qualification standard requirements in effect at the time of reentry to the occupation. |
| `\bcertification` | 86 | Basic Board Certification - All APN (NPs) must maintain full and current basic board certification in one of the following: Family Nurse Practitioner (FNP), Adult Nurse Practitioner (ANP), Adult-Gerontology Primary Care Nurse Practitioner (AGPCNP), Acute Care Nurse Practitioner (ACNP), Adult-Gerontology Acute Care Nurse Practitioner (AGACNP), or Gerontology Nurse Practitioner (GNP) from one of the following: the American Nurses Credentialing Center (ANCC), American Academy of Nurse Practitioners Certification Board (AANPCB), or other nationally recognized certifying body in the area in which the Nurse Practitioner is academically prepared. |
| `\byou must\b` | 80 | To qualify based on education for this grade level you must have successfully completed a Ph.D. or equivalent doctoral degree or 3 full years of progressively higher-level graduate education leading to such a degree in a field which demonstrates the knowledge, skills, and abilities necessary to perform the work of the position, such as advanced level (Ph.D., etc.) degree in accounting, business administration (DBA, etc.) with a concentration in accounting, etc. (Note: You must attach a copy of your transcripts.) |
| `\bapplicants\b` | 79 | Professional registration or licensure -- Current registration as an Engineer Intern (EI), Engineer in Training (EIT)1 , or licensure as a Professional Engineer (PE) by any State, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\bapplicants\b` | 78 | Professional Registration or Licensure -- Current registration as an Engineer Intern (EI), Engineer in Training (EIT), or licensure as a Professional Engineer (PE) by any State, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\bapplicants\b` | 78 | Professional registration or licensure -- Current registration as an Engineer Intern (EI), Engineer in Training (EIT)1, or licensure as a Professional Engineer (PE) by any State, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\bapplicants\b` | 77 | Professional Registration or Licensure -- Current registration as an Engineer Intern (EI),Engineer in Training (EIT), or licensure as a Professional Engineer (PE) by any State, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\bapplicants\b` | 76 | Basic Contracting Requirement: A.) A baccalaureate degree from an accredited educational institution authorized to grant baccalaureate degrees OR B.) a current civilian employee in DoD or member of the Armed Forces, who occupied an 1102 position, contracting officer position, or comparable military contracting position with authority to award or administer contracts above the simplified acquisition threshold on or before September 30, 2000 are excluded from the requirements of "A" above.*Applicants MUST provide copies of official transcripts. |
| `\bcertification` | 76 | May qualify based on being covered by the Grandfathering Provision as described in the VA Qualification Standard for this occupation (only applicable to current VHA employees who are in this occupation and meet the criteria)All persons employed in VHA as a dietitian on the effective date of this qualification standard are considered to have met all qualification requirements for the title, series and grade held, including positive education and registration requirements or board certification, if applicable. |
| `\bcertification` | 74 | Work Environment: The work environment involves high risks with exposure to potentially dangerous situations or unusual environmental stress, such as working with high-voltage electrical equipment (.001 volts to 16 I ,000 volts as general criteria), extreme outdoor weather conditions, and emergency situations at all hours of the day and any day, and foreign electrical systems. Position may require accredited nationally recognized certification for fixed and swing boom cranes, aerial man-lifts, and/or material handling equipment. |
| `\byou must\b` | 69 | GS-07 Dietitian (Clinical) (Entry Level Developmental) - No additional requirements beyond the basic requirements.GS-09 Dietitian (Clinical) (Developmental) - Experience/Education Requirement: In addition to meeting the basic requirements, to qualify for the GS-09 you must have at least 1 year of experience equivalent to the next lower grade level (GS-7) OR a master's degree from a regionally accredited university or college in the field of dietetics or closely related field. |
| `\blicense` | 68 | Individuals who have or have had multiple licenses and had any such license revoked for professional misconduct, professional incompetency or substandard care, or who surrendered such license after receiving written notice of potential termination of such license by the state for professional misconduct, professional incompetence, or substandard care, are not eligible for appointment to the position unless such revoked or surrendered license is fully restored (38 U.S.C 7402(f)). |
| `\bapplicants\b` | 67 | (EI), Engineer in Training (EIT)1, or licensure as a Professional Engineer (PE) by any state, the District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test (e.g., State grandfather or eminence provisions) are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\bcombination of\b` | 64 | (2) Candidates may also qualify through a combination of education and experience: at least 4 years of accounting experience or an equivalent combination of accounting experience, college-level education, and training that provided professional accounting knowledge AND 24 semester hours in accounting/auditing courses, which may include up to 6 hours of business law, OR a certificate as a Certified Public Accountant or Certified Internal Auditor. |
| `\bcombination of\b` | 63 | Candidates may also qualify through a combination of education and experience: at least 4 years of accounting experience or an equivalent combination of accounting experience, college-level education, and training that provided professional accounting knowledge AND 24 semester hours in accounting/auditing courses, which may include up to 6 hours of business law, OR a certificate as a Certified Public Accountant or Certified Internal Auditor. |
| `\byou must\b` | 62 | Written Test -- Evidence of having successfully passed the Fundamentals of Engineering (FE)2 examination or any other written test required for professional, In addition to meeting the basic requirement above, to qualify for this position you must also meet the qualification requirements listed below: registration by an engineering licensure board in the various States, the District of Columbia, Guam, and Puerto Rico. |
| `:\s*$` | 59 | (Applicants pending the completion of educational requirements may be referred and tentatively selected but may not be hired until the education requirements are met.) Must be a graduate of a school of professional nursing approved by the appropriate accrediting agency and accredited by one of the following accrediting bodies at the time the program was completed by the applicant: |
| `\bcombination of\b` | 58 | Completed a Ph.D. or equivalent doctoral degree or 3 full years (54 semester hours) of progressively higher level graduate education leading to such a degree, such education must be in one or a combination of the following fields: accounting, business, finance, law, contracts, purchasing, economics, industrial management, marketing, quantitative methods, or organization and management or LL.M., if related. |
| `\bcertification` | 57 | Candidates who otherwise meet the basic requirements, but do not possess the required licensure and/or certification, may be appointed at the entry step of the Nurse II, as a Graduate Nurse Technician - Nurse Practitioner on a temporary appointment up to any period not-to-exceed one year and a day under the authority of 38 U.S.C. Â§ 405(c)(2)(B). |
| `\byou must\b` | 56 | GS-09 Dietitian (Clinical) (Developmental) - Experience/Education Requirement: In addition to meeting the basic requirements, to qualify for the GS-09 you must have at least 1 year of experience equivalent to the next lower grade level (GS-7) OR a master's degree from a regionally accredited university or college in the field of dietetics or closely related field. |
| `\bapplicants\b` | 55 | (2) Grade-Point Average (G.P.A.) - Applicants must have a grade-point average of either (a) 3.0 or higher out of a possible 4.0 ("B" or better) as recorded on your official transcript, or as computed based on 4 years of education, or as computed based on courses completed during the final 2 years of the curriculum |
| `\bapplicants\b` | 55 | Bar Membership: Applicants must currently be a member in good standing (as defined by the pertinent bar) of the bar of the highest court of a State, U.S. territory, the District of Columbia, or Commonwealth of Puerto Rico. As noted below, proof of such membership and good standing must be submitted with your application materials. |
| `\bcertification` | 55 | Candidates who otherwise meet the basic requirements, but do not possess the required APN (CNA) licensure and/or certification, may be appointed at the entry step of the Nurse II, as a Nurse Anesthetist on a temporary appointment up to any period not-to-exceed one year and a day under the authority of 38 U.S.C. Â§ 7405(c)(2)(B). |
| `\bsubmit(ted\|ting)?\b` | 55 | If you are currently serving under a career Senior Executive Service appointment, are eligible for reinstatement into the Senior Executive Service, or have completed a Senior Executive Service Candidate Development Program (SES CDP) approved by OPM, you only need to submit a two-page resume and personnel action showing you have held a career SES position. |
| `\bcertification` | 55 | NOTE: Grandfathering Provision - All persons currently employed in VHA in 0610 series and an APN (CNA) assignment that are also performing the duties as described in the qualification standard on the effective date of the standard (1/29/2024) are considered to have met all qualification requirements for the grade held including positive education and licensure/certification. |
| `\bcertification` | 55 | NOTE: Grandfathering Provision - All persons currently employed in VHA in 0610 series and an APN (NP) assignment that are also performing the duties as described in the qualification standard on the effective date of the standard (1/29/2024) are considered to have met all qualification requirements for the grade held including positive education and licensure/certification. |
| `\bapplicants\b` | 55 | Professional registration-Current registration as a professional engineer by any State, District of Columbia, Guam, or Puerto Rico. Absent other means of qualifying under this standard, those applicants who achieved such registration by means other than written test are eligible only for positions that are within or closely related to the specialty field of their registration. |
| `\byou must\b` | 54 | Although a specific length of time and experience is not required for most blue-collar positions, you must meet any screen-out element listed and show through experience and training that you possess the quality level of knowledge and skill necessary to perform the duties of the position at the level for which you are applying. |
| `\byou must\b` | 54 | Although a specific length of time and experience is not required for most blue-collar positions, you must meet any screen-out element listed, and show through experience and training that you possess the quality level of knowledge and skill necessary to perform the duties of the position at the level for which you are applying. |
| `\byou must\b` | 54 | You must have 5 years of broad, professional legal experience in matters that demonstrate a thorough and wide knowledge of basic principles in the legal profession and (a) outstanding technical competence in the original successful solution of unusual and complex problems or (b) ability in the planning, direction, or coordination of a legal problem. |
| `\bcombination of\b` | 53 | A combination of education and experience -- college-level education, training, and/or technical experience that furnished (1) a thorough knowledge of the physical and mathematical sciences underlying professional engineering, and (2) a good understanding, both theoretical and practical, of the engineering sciences and techniques and their applications to one of the branches of engineering. |
| `\bcombination of\b` | 53 | Combination of Education and Experience: College-level education, training, and/or technical experience that furnished (1) a thorough knowledge of the arts and sciences underlying professional architecture, and (2) a good understanding, both theoretical and practical, of the architectural principles, methods, and techniques and their applications to the design and construction or improvement of buildings. |
| `\byou must\b` | 53 | Note: If you are a member of the SES or have been certified through successful participation in an OPM approved SES Candidate Development Program (SESCDP), or have SES reinstatement eligibility, you must attach proof (e.g., SF-50, Certification by OPM's SES Qualifications Review Board (QRB)) of your eligibility for noncompetitive appointment to the SES. |
| `\bcombination of\b` | 52 | (2) Candidates may also qualify through a combination of education and experience: at least 4 years of accounting experience or an equivalent combination of accounting experience, college-level education, and training that provided professional accounting knowledge AND 24 semester hours in accounting/auditing courses, which may include up to 6 hours of business law, |
| `\bcertification` | 52 | All APN (NPs) must maintain full and current board certification in an area of clinical specialty from one of the following: the American Nurses Credentialing Center (ANCC), American Academy of Nurse Practitioners Certification Board (AANPCB), or other nationally recognized certifying body in the area in which the Nurse Practitioner is academically prepared. |
| `\bcombination of\b` | 52 | Combination of education and experience -- college-level education, training, and/or technical experience that furnished (1) a thorough knowledge of the physical and mathematical sciences underlying professional engineering, and (2) a good understanding, both theoretical and practical, of the engineering sciences and techniques and their applications to one of the branches of engineering. |
| `\byou must\b` | 52 | Is an active member in good standing in the Bar of a State, Territory of the United States, the District of Columbia, or Commonwealth of Puerto Rico. You must be a member in good standing of a state, territory of the United States, District of Columbia, or Commonwealth of Puerto Rico bar. |
| `\bapplicants\b` | 51 | Applicants for the GS-9 grade level must possess at least one full year of experience (equivalent to at least the GS-7 level in the Federal Service) serving in a position that supports contracting officers for all aspects of contracting transactions from initiation to recommendation of award for off-the-shelf items or services |
| `\bcombination of\b` | 51 | Combination of education and experience -- college-level education, training, and/or technical experience that furnished (1) a thorough knowledge of the physical and mathematical sciences underlying engineering, and (2) a good understanding, both theoretical and practical, of the engineering sciences nd techniques and their applications to one of the branches of engineering. |
| `:\s*$` | 51 | If you do not meet the residency requirement and you have been physically located in a foreign location for more than two of the last five years, you may request an exception to determine if you are eligible for a residency waiver by meeting one or more of the following conditions: |

**Residual loss (round 1 manual review, 2026-11-20):** about 3 of the 40 longest dropped units contained skill content (an electrical screen-out element, a contracting-support experience requirement, a legal experience requirement). The rest are eligibility requirements (degrees, GPA, licensure, bar membership, time in grade, residency) or application instructions. No extra keep patterns were added.

## Tags per posting group, before vs after

| tau | min / median / max (before) | min / median / max (after) | mean (before) | mean (after) | 0 tags (before) | 0 tags (after) | > 80% (before / after) | never tagged (before) | never tagged (after) |
|---|---|---|---|---|---|---|---|---|---|
| 0.35 | 0 / 9 / 31 | 0 / 3 / 13 | 9.9 | 3.5 | 23 (5.1%) | 29 (6.4%) | none / none | none | none |
| 0.40 | 0 / 4 / 20 | 0 / 2 / 12 | 5.5 | 2.6 | 57 (12.6%) | 62 (13.7%) | none / none | none | Active Learning |
| 0.45 | 0 / 2 / 15 | 0 / 1 / 12 | 2.6 | 1.6 | 136 (30.2%) | 145 (32.2%) | none / none | none | Reading Comprehension, Active Learning |
| 0.50 | 0 / 0 / 11 | 0 / 0 / 9 | 1.2 | 0.9 | 245 (54.3%) | 249 (55.2%) | none / none | Reading Comprehension, Active Learning, Persuasion | Reading Comprehension, Science, Critical Thinking, Active Learning, Persuasion |

## Skill prevalence (share of posting groups tagged), before vs after

Sorted by `after` at tau 0.35. **Bold !** = more than 80% of groups.

| skill | 0.35 before | 0.35 after | 0.40 before | 0.40 after | 0.45 before | 0.45 after | 0.50 before | 0.50 after |
|---|---|---|---|---|---|---|---|---|
| Management of Personnel Resources | 63.6% | 41.9% | 42.8% | 31.0% | 23.5% | 22.0% | 11.8% | 10.6% |
| Equipment Selection | 67.4% | 35.9% | 42.4% | 21.1% | 18.6% | 11.3% | 5.5% | 4.7% |
| Operations Analysis | 63.6% | 29.7% | 37.9% | 21.3% | 16.4% | 10.6% | 6.9% | 5.3% |
| Systems Analysis | 58.8% | 22.6% | 36.8% | 15.7% | 16.9% | 8.2% | 7.1% | 4.0% |
| Complex Problem Solving | 43.2% | 15.5% | 23.5% | 13.3% | 12.6% | 9.8% | 7.1% | 6.4% |
| Quality Control Analysis | 41.5% | 15.1% | 25.3% | 11.1% | 12.2% | 5.8% | 4.4% | 2.7% |
| Operations Monitoring | 46.3% | 14.0% | 24.6% | 11.5% | 14.6% | 7.1% | 7.5% | 4.2% |
| Instructing | 37.9% | 13.5% | 19.5% | 9.1% | 10.2% | 6.7% | 2.2% | 2.0% |
| Monitoring | 41.5% | 12.9% | 27.1% | 10.4% | 12.6% | 6.9% | 3.5% | 2.0% |
| Service Orientation | 33.3% | 12.9% | 13.7% | 7.3% | 3.8% | 2.7% | 0.9% | 0.9% |
| Coordination | 31.9% | 11.5% | 19.3% | 9.1% | 9.3% | 7.1% | 4.0% | 2.9% |
| Management of Financial Resources | 22.4% | 10.9% | 12.6% | 7.1% | 6.0% | 5.1% | 3.5% | 3.1% |
| Installation | 33.9% | 10.6% | 17.7% | 8.6% | 8.9% | 6.4% | 6.2% | 5.1% |
| Management of Material Resources | 41.5% | 10.2% | 19.1% | 7.3% | 7.1% | 3.3% | 2.0% | 0.7% |
| Writing | 19.3% | 10.0% | 13.5% | 8.9% | 10.0% | 7.8% | 7.8% | 6.4% |
| Learning Strategies | 30.8% | 9.8% | 14.6% | 6.2% | 5.5% | 3.5% | 2.2% | 2.2% |
| Troubleshooting | 25.3% | 8.0% | 12.0% | 7.3% | 6.7% | 5.3% | 3.5% | 3.3% |
| Systems Evaluation | 35.5% | 7.8% | 19.7% | 6.2% | 7.5% | 4.9% | 4.2% | 3.5% |
| Speaking | 19.3% | 7.1% | 14.9% | 6.7% | 9.8% | 4.2% | 7.3% | 3.5% |
| Time Management | 15.1% | 6.9% | 5.1% | 3.5% | 3.3% | 2.2% | 0.7% | 0.7% |
| Equipment Maintenance | 34.1% | 6.7% | 20.0% | 5.1% | 10.4% | 4.7% | 5.3% | 3.3% |
| Negotiation | 15.1% | 6.2% | 9.3% | 4.9% | 4.9% | 4.0% | 2.4% | 2.4% |
| Judgment and Decision Making | 16.4% | 5.8% | 5.5% | 3.8% | 2.2% | 2.0% | 1.1% | 1.1% |
| Programming | 15.3% | 5.8% | 8.2% | 4.4% | 3.5% | 2.9% | 0.9% | 0.7% |
| Repairing | 24.2% | 4.7% | 14.4% | 4.7% | 6.0% | 3.5% | 3.3% | 2.2% |
| Technology Design | 25.7% | 4.2% | 12.4% | 2.7% | 6.2% | 1.8% | 2.2% | 0.9% |
| Operation and Control | 27.1% | 3.1% | 13.7% | 2.4% | 5.5% | 1.8% | 1.1% | 0.4% |
| Social Perceptiveness | 8.9% | 2.7% | 5.3% | 2.7% | 2.0% | 0.4% | 0.7% | 0.4% |
| Reading Comprehension | 15.3% | 2.0% | 3.3% | 0.7% | 0.4% | 0.0% | 0.0% | 0.0% |
| Science | 9.5% | 2.0% | 2.9% | 1.1% | 1.6% | 0.4% | 0.4% | 0.0% |
| Mathematics | 5.1% | 1.6% | 2.4% | 0.9% | 1.6% | 0.7% | 0.9% | 0.2% |
| Critical Thinking | 10.6% | 1.3% | 3.5% | 0.9% | 0.9% | 0.4% | 0.4% | 0.0% |
| Persuasion | 5.8% | 0.4% | 2.7% | 0.2% | 0.2% | 0.2% | 0.0% | 0.0% |
| Active Learning | 4.7% | 0.4% | 0.7% | 0.0% | 0.2% | 0.0% | 0.0% | 0.0% |
| Active Listening | 2.0% | 0.4% | 0.4% | 0.2% | 0.4% | 0.2% | 0.2% | 0.2% |

## Lowest max cosine over all groups (skills that are hard to tag)

Under `after`, a skill counts only where it is a sentence's top skill. Never a top skill: none.

| skill | max cosine (before) | max counted cosine (after) |
|---|---|---|
| Active Learning | 0.457 | 0.378 |
| Persuasion | 0.469 | 0.469 |
| Reading Comprehension | 0.488 | 0.442 |
| Science | 0.513 | 0.486 |
| Service Orientation | 0.543 | 0.543 |
| Operation and Control | 0.549 | 0.549 |
| Instructing | 0.557 | 0.557 |
| Social Perceptiveness | 0.576 | 0.576 |
| Coordination | 0.577 | 0.577 |
| Programming | 0.581 | 0.581 |

## Hand-check sample (after, tau 0.40)

- `reports/sprint5_posting_skills_r2_sample.csv`: 20 groups (seed 43), at most 3 tagged skills per group (random, same seed) plus the 2 highest-cosine untagged skills that some sentence counts for.
- Rows: 67 (33 tagged, 34 untagged). Tagged rows before the cap: 55. Groups with fewer than 2 untagged candidates: 6.
