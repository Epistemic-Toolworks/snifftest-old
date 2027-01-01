# Candidate races: the gated neighbour rule (instruction for a later session)

Decided 20 December 2026, approved by the owner. If you port the study checks into the page, use this rule for files of kind "races" (one contest per district, each district with its own candidates) and nothing looser.

The rule, the same for every station and every file:
1. The rows (neighbour) check may mark a station only if at least one other station lies in its own small area (section, municipality or whatever the reader gives). A station alone in its area gets no neighbour mark.
2. Where an earlier result for the same station exists, the station is marked only if it also still breaks from that result: scale today's expected votes by how the station stood against its neighbours then (its votes over the votes its neighbours implied, between 0 and 3), and keep the mark only if its most extreme cell is still at least 3 spread units off (slips.NEAR) in the same direction. Where there is no earlier result (no earlier file, station not matched, party column absent, or under 10 votes expected then), rule 1 alone decides.
3. No group-specific handling and no looser variant. The loose rows check (study/slips.py as frozen) is not for races.

Why: in a candidate race a lone station is compared with its whole district, so the check mostly finds places that vote differently (a reserve, a remote village, a stronghold). In the 94 unseen race files it marked 18,450 stations, 13,166 of them in Mexico's five federal files; with the rule: 10,148 (66.2 to 36.4 per 10,000), Mexico 160.2 to 76.1, the rest 26.9 to 19.8. The planted-mistake catch of the rows check goes from 31.4% to 27.0%.
Candidate races remain the weakest case. Say so wherever the check is shown.

Implementation: study/races_gate.py (gated_marks, prior_table, PRIOR). Earlier results exist in the data folder only for Mexico 2021 (from 2018) and Mexico 2024 Deputies and Senate (from 2021); add an entry to PRIOR when another earlier file is read at station level. Numbers: snifftest-study-data/_derived/races_gate/README.md.
