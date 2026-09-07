# Experiment protocol

Use this protocol only for work classified as an experiment. Project-specific
contracts may strengthen it.

## 1. Read and reconcile

Read the current view and relevant authoritative artifacts. Confirm the active
baseline, parent version, data/evaluation contract, completed stages, known
failures, do-not-repeat entries, and prerequisites.

## 2. Difference audit

Search the experiment index, event ledger, configs, scripts, run outputs,
reports, release records, and equivalent methods. State:

1. whether the same or an equivalent experiment exists;
2. its result and verdict;
3. why it failed or did not advance;
4. what substantive new information exists now;
5. why the proposed experiment is not a rerun.

Changing only a seed, run name, output directory, small epoch count, nearby
threshold, or renamed equivalent feature is normally not substantive.

If equivalent, create `duplicate_blocked`, update the do-not-repeat registry as
needed, and stop before consuming material resources.

## 3. Pre-register

Create an EXP record with status `pre_registered` before formal evaluation.
Freeze at least:

- question and hypothesis;
- parent version and relevant repository commits;
- material difference from history;
- training and validation populations;
- folds/groups/time splits and exclusions;
- inputs, labels/supervision, model, loss, decoder, gates, fallback;
- fixed seeds and resource budget;
- modules allowed and forbidden to change;
- primary, coverage, safety, latency, and stability metrics as applicable;
- acceptance, stopping, and rollback conditions;
- expected artifacts.

Do not revise a frozen gate after observing the formal target result and present
it as the same experiment.

## 4. Implement and verify

Reuse validated assets when appropriate, isolate training from evaluation, keep
recoverable checkpoints for long runs, and stop on leakage or invalid metrics.
Record material deviations from the pre-registration.

## 5. Evaluate

Use the project's configured contract. For model-output changes, the optional
three-track contract is:

- overall generalization;
- frozen core-business stability;
- coverage and safe fallback.

Also assess engineering constraints when they are part of the pre-registration.
Do not improve reported accuracy by silently changing the denominator,
excluding hard cases, or reducing coverage.

## 6. Issue one verdict

- `promote`: all promotion gates pass.
- `shadow`: useful evidence exists but default output must not change.
- `reject`: the formal attempt failed and its evidence is preserved.
- `blocked`: prerequisites, data, permission, dependency, or external conditions
  prevent a valid result.
- `duplicate_blocked`: the work is substantively equivalent to prior evidence.

Map every gate to evidence. Avoid ambiguous primary verdicts.

## 7. Update the route

Update the experiment index, current best result, stable version if promoted,
do-not-repeat registry, remaining risks, and roadmap. Remove disproved routes
from the current plan while retaining their evidence records.

