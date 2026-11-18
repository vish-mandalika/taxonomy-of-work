# Sprint 4 cluster review

Run `rules-v2_hdbscan_u10n30_mcs10_ms1_seeds10`, persistent topics, fallback at global p10 / margin 0.05.
Evidence: `reports/sprint4_cluster_review_pack.md` (random samples, seed 42) and `reports/sprint4_topic_diversity.csv`.

Topics reviewed: three flagged by the fallback step (043, 034, 044), two contrast topics picked by rule v2 (060, 068), and two persistent topics with low source diversity (000, 004).

Verdicts: **clean** = one type of work; **mixed** = two or more distinct types of work; **catch-all** = shared wording, no shared work; **employer-grouped** = shared agency or client, different work.

## Summary

| Topic | Verdict | Action | Reason |
|---|---|---|---|
| 043 | clean | merge candidate (with 045) | Supervision and oversight of staff; same work as 045 |
| 034 | clean (broad) | flag for O*NET purity check | Real compliance/policy theme, but "compliance" pulls in general management statements; largest fallback absorber |
| 044 | employer-grouped | flag for purity check; candidate for masked re-embed test | Military vocabulary groups HR, legal, testing and safety work; fallback is 0 of 5 |
| 060 | clean | keep | Analysis and improvement of program operations |
| 068 | clean | keep | HR management and advisory services, including military HR |
| 000 | clean, low source diversity | keep, flag | All 15 statements from one posting |
| 004 | employer-grouped, low source diversity | flag; same parent as 008/010 | Veteran care across dietitian, PT and nursing; one template is 41% of statements |

Main findings:

1. **Persistence alone doesn't guarantee a good topic.** 000 is persistent because it comes from a single posting, and 004 because one sentence repeats 14 times. 6 of 43 persistent topics have low source diversity (n_postings ≤ 3 or top-text share ≥ 0.3).
2. **There is an employer effect, but it is limited.** 044 groups by military vocabulary, and its military HR statements overlap with 068, the work-based HR topic. This is the case the stoplist decision anticipated: masked re-embedding is the follow-up test.
3. **The fallback adds noise to broad topics.** 043 (2 of 5 fallback off-theme) and 044 (0 of 5 fit) receive weaker fallback statements than their cores. Purity should be compared on core-only vs core+fallback.
4. **Some boundaries are unclear.** 034/060 (policy impact reviews appear in both), 043/045 (supervision), 068/072 (HR/classification) and 004/008/010 (patient care). These are inputs to the hierarchy step.

---

## Topic 043 — Supervise and oversee staff and unit operations

**Verdict:** clean

**Can the work be described in one sentence?** yes
**Main theme:** supervising staff and overseeing the operations of an organizational unit (branch or division)
**Off-theme statements:** 2 of 10, e.g. "Provide oversight, guidance and training on SharePoint to unit members" (training), "Organize and summarizing information for the branch or division chief…" (supporting the leader, not leading)
**If mixed, sub-themes:** N/A
**Fallback statements fit?** 3 of 5 belong. Don't belong: "Perform advanced engineering functions, often in a leadership capacity…" (engineering), "Perform duties as the Directorate of Aviation Operations Ground Safety Officer…" (safety)
**Employer effect:** no (18 postings, 15 agencies; only 2 of 10 core statements mention the Navy)

**Action:** merge candidate (with 045). The 045 sample also covers branch management and supervising employees; no clear difference in work was found. Put 043 and 045 under the same parent in the hierarchy; the leaves are not merged now.

**Notes for Abhi (naming):** The keyword name lists organizational units (branch, division, oversight), not work. Suggested name: "Supervise staff and oversee unit operations". Name 043 and 045 so any difference between them is visible.

**Notes for Sid (O*NET match):** Candidate GWAs: "Coordinating the Work and Activities of Others" and "Guiding, Directing, and Motivating Subordinates". The fallback fit (3 of 5) is worse than the core (8 of 10), so compare purity on core-only vs core+fallback. 043 competes with 044, 036 and 037 (126 low-margin statements), so expect matches spread across several management GWAs.

---

## Topic 034 — Interpret policies and evaluate compliance with regulations

**Verdict:** clean (broad)

**Can the work be described in one sentence?** yes
**Main theme:** interpreting, developing and applying policies and regulations, and checking operations against them
**Off-theme statements:** 3 of 10 (+1 borderline), e.g. "Ensure adherence to program performance requirements by maintaining compliance with cost, schedule, and performance metrics" (performance management), "Consult with other Library of Congress organizations for compatibility with existing systems and policies" (coordination), "Manage union relationships, overall Division customer satisfaction, resource budgeting… and management of compliance items" (general management; compliance is one item in a list). Borderline: "Monitor regulatory environment to anticipate changing priorities, program objectives, staffing and financial resources" (closer to planning).
**If mixed, sub-themes:** Two related strands, too intertwined to split: (a) evaluating operations against rules (e.g. prior-service determination, identifying non-compliance, IRM governance) and (b) developing or interpreting policy (e.g. RMF policies, updating policies and procedures). Several statements do both.
**Fallback statements fit?** 4 of 5 sampled belong (29 unique fallback texts in total; not all reviewed). Doesn't belong: "Provide litigation legal support to the regulatory permit program" (legal work).
**Employer effect:** no (45 postings, 28 agencies)

**Action:** flag for O*NET purity check. The theme is real, but the word "compliance" pulls in statements whose main work is something else. 034 receives the most fallback statements of any topic (34), and it competes with 018 safety, 069 procurement and 066 employee relations.

**Notes for Abhi (naming):** The keyword name is a list of near-synonyms (compliance, policies, regulations, procedures), not an activity. Suggested name: "Interpret policies and evaluate compliance with regulations". Boundaries to make clear in the names: 018 (safety compliance: the fallback statement on Federal safety standards could fit either), 060 (reviewing the impact of proposed policy changes appears in both topics).

**Notes for Sid (O*NET match):** Candidate GWA: "Evaluating Information to Determine Compliance with Standards". The policy-development strand may match a different activity; let the matching decide. Expect lower purity because the topic spans 28 agencies and many fields. Compare core-only vs core+fallback here in particular. Watch for statements that match O*NET safety or HR tasks (018, 066 overlap).

---

## Topic 044 — Military personnel administration (mixed with other military work)

**Verdict:** employer-grouped

**Can the work be described in one sentence?** no. The shared thread is military vocabulary (Army, Air Force, DoD, commanders), not one type of work.
**Main theme:** the largest strand is military HR administration and advisory work (5 of 10); the rest is other work for military organizations
**Off-theme statements:** 5 of 10 relative to the military HR strand, e.g. "Advise and assist boards/panel members in resolving military personnel law issues…" (legal), "Conduct test for military and commercial systems/programs" (testing), "Provide care and supervision… for program participants…" (program care), "Ensure assigned area achieves and maintains standards for DoD certification and national accreditation" (accreditation)
**If mixed, sub-themes:** military HR advisory and records (5) / legal advice on military records and personnel law (2) / unrelated work linked by military vocabulary (3)
**Fallback statements fit?** 0 of 5 belong. All five (command policy, a contracting division chief, Army safety inspections, safety instructions, Air Force safety programs) are pulled in by military vocabulary, not by the work.
**Employer effect:** yes. Remove the military words and the statements fall apart into HR, legal, testing, safety and contracting work. The military HR statements here also overlap with 068: 068 contains "Provide human resources management (military) advisory services to commanders…" and "Serve as advisor to commanders on assigned unit human resources (HR) programs". So the same kind of work is split between two topics by vocabulary.

**Action:** flag for O*NET purity check. Record 044 as the main case for the masked re-embedding follow-up from the stoplist decision. Leaves are frozen, so nothing is split now. In the hierarchy, 044 most likely belongs under the same parent as 068 (HR).

**Notes for Abhi (naming):** Don't name it "army/military". If it keeps one name, name the majority work, e.g. "Administer military personnel programs and advise commanders", and mark the topic as mixed. Stoplist candidates found here: dod, ng, air force, commanders (already on the list), guard and officer (generic job words, need judgment).

**Notes for Sid (O*NET match):** Expect low purity: O*NET has no "military" activity, so matches should split between HR tasks and legal tasks. Compare core-only vs core+fallback, since none of the 5 sampled fallback statements fit. If purity is low, that supports running the masked re-embedding test.

---

## Topic 060 — Analyze and improve program operations (contrast)

**Verdict:** clean

**Can the work be described in one sentence?** yes
**Main theme:** monitoring, analyzing and evaluating program operations and performance, and making changes to improve them
**Off-theme statements:** 0 of 10 (+1 borderline: "Identify and integrate significant policies, procedures, practices and systems that may impact assigned programs", closer to 034)
**If mixed, sub-themes:** N/A
**Fallback statements fit?** 4 of 5 belong. Borderline-off: "Plan, direct, coordinate, evaluate and report financial, programmatic and technical issues relative to planning, programming, budgeting, and funding…" (mainly budget work)
**Employer effect:** no (26 postings, 21 agencies)

**Action:** keep

**Notes for Abhi (naming):** The keyword name is close but not an activity. Suggested name: "Analyze and improve program operations". Boundary with 034: "Review new or proposed legislation, regulations, or policies… impact on programs" landed here, while a near-identical statement landed in 034.

**Notes for Sid (O*NET match):** Candidate GWAs: "Analyzing Data or Information" and "Developing Objectives and Strategies"; also check Management Analyst task statements. Extraction error example for the extraction report: "Program objectives and performance improvement strategies" has no verb, so it is a fragment rather than a task statement.

---

## Topic 068 — Provide HR management and advisory services (contrast)

**Verdict:** clean

**Can the work be described in one sentence?** yes
**Main theme:** managing HR operations and systems and advising leaders on HR matters (staffing, classification, pay, personnel actions)
**Off-theme statements:** 1 of 10 (+1 borderline), e.g. "Provide and coordinate clinical related Employee Health services working in conjunction with the Human Resources department" (occupational health). Borderline: "Advise and consult with HRSP/JTFA leadership and others on the status of all cases and matters" (unclear what the cases are)
**If mixed, sub-themes:** N/A
**Fallback statements fit?** 5 of 5 belong
**Employer effect:** no (21 postings, 18 agencies). It includes military HR statements, which shows the work grouping correctly regardless of employer, in contrast to 044.

**Action:** keep

**Notes for Abhi (naming):** The keyword name repeats "human resources" in several forms. Suggested name: "Provide HR management and advisory services". Boundary with 072 (position classification): consider whether 068 and 072 should share an HR parent.

**Notes for Sid (O*NET match):** Candidate GWA: "Staffing Organizational Units", plus O*NET Human Resources Specialist task statements. This should be one of the higher-purity topics and a good reference point against 044.

---

## Persistent, low source diversity

### Topic 000 — Administer and manage polygraph examinations

**Verdict:** clean, low source diversity

**Can the work be described in one sentence?** yes
**Main theme:** administering, reviewing and coordinating polygraph examinations
**Off-theme statements:** 0 of 10
**Fallback statements fit?** none assigned
**Employer effect:** no. "DEA" appears throughout, but every statement is about polygraph work; remove "DEA" and they still belong together.

**Action:** keep, flagged. All 15 statements come from one posting ("Criminal Investigator – Polygraph Coordinator"), so the topic is persistent because the statements are so similar, not because many postings share this work.

**Notes for Abhi (naming):** Suggested name: "Administer and review polygraph examinations". Drop "dea" and "foreign" from the name.

**Notes for Sid (O*NET match):** Purity will look artificially high because the topic comes from a single posting; report it with its source diversity. In the hierarchy, a candidate to share a parent with the provisional leaf 032 (criminal investigations).

### Topic 004 — Patient care for veterans (dietetics, physical therapy, nursing)

**Verdict:** employer-grouped, low source diversity

**Can the work be described in one sentence?** no, not as one type of work. The shared thread is the client (Veterans) and the VA.
**Main theme:** clinical care and care coordination for veterans across several health professions
**Off-theme statements:** 2 of 10 (relative to clinical care), e.g. "Meet the needs of the internal and external customers while supporting VA missions" (generic), and the template "Ensure continuous improvement of safe and quality care of Veterans" (×14, too vague to be a task)
**If mixed, sub-themes:** physical therapy / dietetics and caregiver education / care coordination
**Fallback statements fit?** 2 of 2 belong (care evaluation, care scheduling)
**Employer effect:** yes. 28 postings but 1 agency; remove "Veteran" and the statements spread into PT, dietetics and nursing work, which have their own topics (010, 008).

**Action:** flag. In the hierarchy, put it under the same parent as 008 (nursing) and 010 (physical therapy). One template accounts for 41% of its statements.

**Notes for Abhi (naming):** Name the work, not the client, e.g. "Provide and coordinate patient care". "veteran" and "veterans" are already on the stoplist.

**Notes for Sid (O*NET match):** Purity depends heavily on how the ×14 template matches. For the extraction report, it's an example of a vague catch-all statement that the guide says to skip.