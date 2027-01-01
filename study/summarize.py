"""Print the comparable numbers from out/<kind>.json, one block per kind.   python -I summarize.py out/fr2022.json ..."""
import json, sys
for f in sys.argv[1:]:
    d = json.load(open(f))
    print(f"\n== {d['kind']} | {d['tested_on']} | polls {d['polls']} | files {d['files']} | threshold {d['threshold']}")
    for p, P in d["predictors"].items():
        for g, r in P["real"].items():
            pl = P.get("planted", {}).get(g)
            mu = P.get("made_up", {}).get(g, {})
            cal = [v for c, x in P["calibration"].items() if g in ("all", c) or (g == "referendum" and c.startswith("Q")) for v in x["cells"]]
            forms = {c: x["form"] for c, x in P["calibration"].items()}
            print(f" {p:6} {g:11} counts {r['counts_25plus']:>8} scored {r['scored']:>8} seen {r['share_can_be_seen']:.3f} | marks {r['marks']:>5} = {r['marks_per_10k']:>6}/10k (far pairs {r['far_pairs']}, polls {r['marked_polls_per_10k']}/10k) "
                  f"| made-up {mu.get('far_pairs_per_10k_mean')}/10k | tail {r['tail']} ordinary {r['ordinary_6plus']} madeup {mu.get('tail_mean')}")
            print(f"        lost: no-pred {r['lost_nothing_to_predict_from']} tiny {r['lost_tiny_option']} total {r['lost_total_not_usual']} near-even {r['lost_too_close_to_even']} | cal cells {len(cal)} range {min(cal) if cal else None}-{max(cal) if cal else None} out {sum(1 for v in cal if not .8<=v<=1.25)} forms {forms if g=='all' else ''}")
            if pl:
                print(f"        planted {pl['planted']} seen {pl['seen']} caught {pl['catch_rate_seen']} marked {pl['marked_rate_seen']} | unseen {pl['unseen']} caught {pl['caught_unseen']} | elsewhere {pl['new_marks_elsewhere']} hidden {pl['hidden']} other-contest {pl['other_contest_marked_rate']}")
                print("        bands", {k: (v['plants'], v['rate']) for k, v in pl['by_band'].items()})
    if "planted_in_round1" in d: print(" round-1 plants:", d["planted_in_round1"])
