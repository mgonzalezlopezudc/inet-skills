# Assess assertions outside the audited standard

Ask whether the assertion checks a specific behavior worth preserving and would detect a plausible regression in it. Keep the primary verdict **Outside standard scope** and make two separate judgments.

1. **Correctness.** Identify the contract source, such as an API, design decision, reference simulator, or approved baseline. Apply the same false-pass and false-rejection checks used for normative claims. A baseline can establish the expected value of a specific run. Fairness across flows or stability across seeds needs observations across the relevant flows or runs.
2. **Usefulness.** Name the fault the assertion could expose. Cite the other test before claiming redundancy. When runtime evidence is in scope, compare a known bad revision or a controlled perturbation with a working control.

| Correctness | Meaning |
| --- | --- |
| Correct | The assertion checks the stated contract within the evaluated fixture and observation boundary. |
| Incorrect | The fixture, observation, or expected result permits a concrete false pass or false rejection for the stated contract. |
| Unresolved | The intended contract or evidence needed to judge the check is missing. Name what would resolve it. |
| Not applicable | A tracking entry or unconditional placeholder has no executable behavior assertion to judge. |

| Usefulness | Meaning |
| --- | --- |
| Useful | The check can detect a concrete, relevant regression at its boundary. |
| Limited | It protects a weaker behavior, depends on a brittle oracle, or cannot distinguish the intended regression under the fixture. |
| Redundant | A named existing check detects the same fault at the relevant boundary with comparable or better coverage. |
| Tracking only | It records missing coverage or an unsupported feature without exercising a behavior. |
| Unresolved | The evidence cannot establish detection value. State what is missing. |

Examples of what to inspect:

- **Configuration validation:** test representative valid and invalid inputs. Match the rejection to the intended parameter and reason, rather than accepting any startup failure.
- **Serialization:** compare with independently derived bytes for fields such as alignment or byte order. A round trip can preserve a shared encoder and decoder error.
- **Cross-simulator comparison:** state which trace properties are expected to agree, align model assumptions and stimuli, and separate allowed timing or ordering differences from meaningful discrepancies.
- **Performance baseline:** verify the metric, units, workload, sample count, and tolerance. Relate the threshold to normal variation and a change worth detecting. A single sink's deviation from its own mean cannot test balance across sinks.

Record the contract and regression even for weak checks. If no regression is detectable, say why. Use the existing evidence field for the contract source and cite any supporting static or runtime evidence in the assessment basis.
