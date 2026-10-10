# Clarity results

Real output of `python -m clarity check`, with the rule profile `config/default.toml`.
Regenerate any block with the command shown above it.

## 1. Golden test: the paper's own case study

Corradini et al. (2018), section 6.1, "Manage Amendment". Fig. 3 (before
re-design) and Fig. 4 (after) were rebuilt as
`fixtures/golden/manage_amendment_before.bpmn` and `..._after.bpmn`.
`tests/test_golden.py` checks this table automatically.

"Not met" means the paper marks the guideline as broken without saying
whether a tool would call it violated or needs review. Element IDs in
brackets are what Clarity flags. For "before", they are exactly the
elements the paper marks with dashed boxes in Fig. 3.

| ID | Guideline | Paper, before | Clarity, before | Paper, after | Clarity, after |
|---:|---|---|---|---|---|
| 4 | Apply symmetric modelling (6.1.5: traded off against ID 14) | discussed | **not implemented yet** | discussed | **not implemented yet** |
| 8 | Provide activity descriptions | not met | violated (B_SendAmendment, T_Discuss, T_SendCommission) | fixed | respected |
| 10 | Use pools consistently | not met | needs_review (Pool_Beneficiaries) | fixed | respected |
| 14 | Use end events consistently | not met | needs_review (End_Accepted, End_NotAccepted) | kept (3 distinct ends) | needs_review |
| 17 | Mark exclusive gateways | not met | violated (Gw_Join) | fixed | respected |
| 19 | Balance gateways | violated | violated (Gw_Accepted) | violated (on purpose) | violated |
| 22 | Use default flows | not met | violated (Gw_Accepted) | fixed | respected |
| 24 | Use message flows | not met | violated (T_SendCommission) | fixed | respected |
| 26 | Document minor details | not met | needs_review (T_Discuss) | fixed | respected |
| 27 | Use a labeling convention | not met | violated (Gw_Accepted) | fixed | respected |
| 32 | Labelling start and end events | not met | violated (End_Accepted, End_NotAccepted) | fixed | respected |
| 50 | Keep a standard format | not met | violated (T_Discuss) | fixed | respected |

- **before**: Score 55 (22 of 50 guidelines checked, 21 applied)
- **after**: Score 93 (22 of 50 guidelines checked, 21 applied)

Notes:
- **ID 19 stays violated after the re-design, as in the paper.** The
  modeller kept separate end events (ID 14) instead of joining the
  branches.
- **ID 14 stays needs_review.** Clarity cannot know whether the three end
  events mean different states. The paper says they do, so a person
  accepts it.
- **ID 8, "before":** the paper names only "Send Amendment" as missing a
  description. Which other activities lacked one is our reconstruction.
- **The score covers only the 22 guidelines Clarity checks**, not all 50.
  Before and after differ by 38 points.

### Full output: before

```
$ python -m clarity check fixtures/golden/manage_amendment_before.bpmn
Clarity check: fixtures/golden/manage_amendment_before.bpmn

 ID  Guideline                                    Status        Elements
------------------------------------------------------------------------------------------
  2  Minimize model size                          respected
  8  Provide activity descriptions                VIOLATED      B_SendAmendment, T_Discuss, T_SendCommission
 10  Use pools consistently                       needs review  Pool_Beneficiaries
 11  Use lanes consistently                       n/a
 12  Use start and end events explicitly          respected
 13  Use start events consistently                respected
 14  Use end events consistently                  needs review  End_Accepted, End_NotAccepted
 15  Restrict usage of terminate end events       respected
 16  Use explicit gateways                        respected
 17  Mark exclusive gateways                      VIOLATED      Gw_Join
 18  Split and join flows consistently            respected
 19  Balance gateways                             VIOLATED      Gw_Accepted
 20  Use meaningful gateways                      respected
 21  Minimize inclusive OR gateways               respected
 22  Use default flows                            VIOLATED      Gw_Accepted
 24  Use message flows                            VIOLATED      T_SendCommission
 26  Document minor details (code part only)      needs review  T_Discuss
 27  Use a labeling convention (code part only)   VIOLATED      Gw_Accepted
 30  Labelling activities (code part only)        respected
 32  Labelling start and end events               VIOLATED      End_Accepted, End_NotAccepted
 34  Labelling XOR gateways                       respected
 50  Keep a standard format                       VIOLATED      T_Discuss

Details:
  [ID 8] B_SendAmendment: Activity 'Send Amendment' has no documentation.
      measured: empty   threshold: non-empty documentation
      fix: Add a short description in the activity's documentation field.
  [ID 8] T_Discuss: Activity 'Discuss with all the involved Organizations about the Amendment' has no documentation.
      measured: empty   threshold: non-empty documentation
      fix: Add a short description in the activity's documentation field.
  [ID 8] T_SendCommission: Activity 'Send Amendment to Commission' has no documentation.
      measured: empty   threshold: non-empty documentation
      fix: Add a short description in the activity's documentation field.
  [ID 10] Pool_Beneficiaries: Pool 'Beneficiaries' shows its internal process, but it is not the main pool 'Project Management'.
      measured: 3 elements inside   threshold: black-box pool for external participants
      fix: If this is an external participant, draw it as an empty (black-box) pool and keep only the message flows.
  [ID 14] End_Accepted: 'Proc_PM' has 2 end events; check whether any of them mean the same end state.
      measured: 2   threshold: 1
      fix: Merge end events that mean the same state; give distinct ones clear, different labels.
  [ID 14] End_NotAccepted: 'Proc_PM' has 2 end events; check whether any of them mean the same end state.
      measured: 2   threshold: 1
      fix: Merge end events that mean the same state; give distinct ones clear, different labels.
  [ID 17] Gw_Join: Exclusive gateway 'Gw_Join' is drawn without its X marker.
      measured: isMarkerVisible=False   threshold: isMarkerVisible=true
      fix: Show the X marker so readers can tell XOR from other gateways.
  [ID 19] Gw_Accepted: Split 'Req. Accepted?' has no matching join: its branches never come back together.
      measured: no join   threshold: a closing XOR join
      fix: Merge the branches with an XOR join before continuing. If the branches end in separate end events on purpose (one end event per outcome, which ID 14 prefers), this is a deliberate trade-off a reviewer can accept.
  [ID 22] Gw_Accepted: Split 'Req. Accepted?' has no default flow.
      measured: no default flow   threshold: 1 default flow
      fix: Mark the 'otherwise' branch as the default flow.
  [ID 24] T_SendCommission: 'Send Amendment to Commission' sends a message, but no outgoing message flow is drawn.
      measured: 0 outgoing message flows   threshold: >= 1 outgoing message flow
      fix: Draw the message flow to the other participant's pool (add a black-box pool for it if needed).
  [ID 26] T_Discuss: Label 'Discuss with all the involved Organizations about the Amendment' has 9 words; it may carry details that belong in documentation.
      measured: 9   threshold: 6
      fix: Keep a short verb + object label (e.g. 'Discuss Amendment') and move the details into the activity's documentation.
  [ID 27] Gw_Accepted: Label 'Req. Accepted?' contains 'Req.' (abbreviation: readers may not know it).
      measured: Req.   threshold: no conjunctions, type words or abbreviations
      fix: Use a short verb + object label, e.g. 'Verifikasi Dokumen'. Write abbreviations in full; split two actions into two activities.
  [ID 32] End_Accepted: One of 2 end events has no label.
      measured: no label   threshold: a label on each of the 2 end events
      fix: Name the state this end event stands for, e.g. 'Klaim ditolak'.
  [ID 32] End_NotAccepted: One of 2 end events has no label.
      measured: no label   threshold: a label on each of the 2 end events
      fix: Name the state this end event stands for, e.g. 'Klaim ditolak'.
  [ID 50] T_Discuss: Activity box is 100x102, off the usual 100x80 (+28% height).
      measured: +28% height   threshold: within 20% of the median size
      fix: Give all activity boxes the same size; a bigger box looks more important to readers.

Score 55 (22 of 50 guidelines checked, 21 applied)
```

### Full output: after

```
$ python -m clarity check fixtures/golden/manage_amendment_after.bpmn
Clarity check: fixtures/golden/manage_amendment_after.bpmn

 ID  Guideline                                    Status        Elements
------------------------------------------------------------------------------------------
  2  Minimize model size                          respected
  8  Provide activity descriptions                respected
 10  Use pools consistently                       respected
 11  Use lanes consistently                       n/a
 12  Use start and end events explicitly          respected
 13  Use start events consistently                respected
 14  Use end events consistently                  needs review  End_Accepted, End_NotAccepted, End_NotProvided
 15  Restrict usage of terminate end events       respected
 16  Use explicit gateways                        respected
 17  Mark exclusive gateways                      respected
 18  Split and join flows consistently            respected
 19  Balance gateways                             VIOLATED      Gw_Accepted
 20  Use meaningful gateways                      respected
 21  Minimize inclusive OR gateways               respected
 22  Use default flows                            respected
 24  Use message flows                            respected
 26  Document minor details (code part only)      respected
 27  Use a labeling convention (code part only)   respected
 30  Labelling activities (code part only)        respected
 32  Labelling start and end events               respected
 34  Labelling XOR gateways                       respected
 50  Keep a standard format                       respected

Details:
  [ID 14] End_Accepted: 'Proc_PM' has 3 end events; check whether any of them mean the same end state.
      measured: 3   threshold: 1
      fix: Merge end events that mean the same state; give distinct ones clear, different labels.
  [ID 14] End_NotAccepted: 'Proc_PM' has 3 end events; check whether any of them mean the same end state.
      measured: 3   threshold: 1
      fix: Merge end events that mean the same state; give distinct ones clear, different labels.
  [ID 14] End_NotProvided: 'Proc_PM' has 3 end events; check whether any of them mean the same end state.
      measured: 3   threshold: 1
      fix: Merge end events that mean the same state; give distinct ones clear, different labels.
  [ID 19] Gw_Accepted: Split 'Amendment Request Accepted?' has no matching join: its branches never come back together.
      measured: no join   threshold: a closing XOR join
      fix: Merge the branches with an XOR join before continuing. If the branches end in separate end events on purpose (one end event per outcome, which ID 14 prefers), this is a deliberate trade-off a reviewer can accept.

Score 93 (22 of 50 guidelines checked, 21 applied)
```

## 2. Diagrams made in demo.bpmn.io

To do: run Clarity on 3 to 5 diagrams drawn by hand in demo.bpmn.io and
paste the output here.
