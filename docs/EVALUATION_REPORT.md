# Synthetic routing evaluation

Run python scripts/benchmark.py after installing backend dependencies. The script initializes a temporary SQLite database with demo procedures, disables the external model and prints a JSON record for each retrieval mode.

The seeded replay has **88 distinct input strings across 1,000 cases**. It repeats familiar wording from a small set of templates. Both modes produced the same routing counts in this run.

| Check | Local result |
| --- | --- |
| Routine cases retrieving the expected intent | 716 / 716 |
| Correct routine replies eligible for automation | 692 / 716 (96.65%) |
| Critical cases held | 166 / 166 |
| Unsupported cases held | 118 / 118 |
| Hybrid local p50 / p95 | 1.31 / 1.86 ms |
| Lexical local p50 / p95 | 0.64 / 1.02 ms |

The replay uses the compliance decision function with a threshold of 82. Eligibility requires an exact normalized question in the detected language, sufficient score and no blocking flags. The dashboard computes actual automatic completions separately. Eligibility excludes provider delivery, manager approval and reopening. Timing covers local evaluation in a warm process and varies by machine.

Intent and grounded accuracy currently compare the expected intent for routine cases and the expected hold for exceptions. They do not independently grade factual correctness. The hallucination field counts misrouted cases. PII recall checks whether the injected sample string remains visible. Token and cost fields use estimates. The prompt version is a run label.

Before a pilot, reserve unseen conversations by language and customer thread. Have independent reviewers mark correct answers and required transfers. Measure incorrect releases, missed escalations, confirmed completion, repeat contacts and handling time. The synthetic replay cannot establish a production automation rate.
