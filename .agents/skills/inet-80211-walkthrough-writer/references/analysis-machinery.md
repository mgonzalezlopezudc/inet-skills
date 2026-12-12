# Shared IEEE 802.11 analysis machinery

Read `examples/ieee80211/analysis/README.md` after the capability and placement checks. Run from the INET root with `scenario` and `session_id` set to the descriptor ID and UTC session ID.

```sh
analyzer=examples/ieee80211/analysis/wifi_analysis.py
python3 "$analyzer" inspect "$scenario"
python3 "$analyzer" run "$scenario" --evidence both --runs 5 --session-id "$session_id"
python3 "$analyzer" report "$scenario" --session-id "$session_id"
python3 "$analyzer" publish "$scenario" --session-id "$session_id" --update
```

Use suite options reported by `inspect`. `run` records scalar/vector evidence for all runs and PCAP evidence for representative run 0. `report` leaves the walkthrough untouched. `publish --update` edits its generated analysis blocks.

Put scenario bindings in the descriptor, feature-specific metrics in the plugin, generation-specific decoding in the typed PHY profile, and cross-suite behavior in the shared analyzer.

## Evidence constraints

- Use one session for matched scalar/vector and PCAP claims. Separate sessions cannot prove event-level causality.
- Publication normally requires five independent scalar/vector runs. A one-run diagnostic is not publication evidence.
- Trust only fields marked authoritative by the typed PHY profile (`legacy`, `ht`, `vht`, `he`, or `eht`). Missing or ambiguous fields remain unknown.
- Preserve script-generated markers, provenance sidecars, hashes, counting semantics, capture points, run/seed scope, and session ledger entries.

## Validation

When analysis machinery changes, run:

```sh
python3 -m unittest discover \
  -s examples/ieee80211/analysis/tests -p 'test_*.py'
```

When AX scalar/vector components change, also run:

```sh
python3 -m unittest discover \
  -s examples/ieee80211ax/analysis -p 'test_*.py'
```
