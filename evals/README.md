# How to read the qualification benchmark

The [results](../reports/evaluation.md) cover synthetic New Cairo inquiries. The rules extractor and the conversation set were developed separately. The authoring process used the same vocabulary, evidence validator and apartment catalog as the application. That makes the benchmark useful for regression testing and limits what it says about unfamiliar wording, dialects or real conversion rates.

## What counts as a correct decision

Each group contains 10 buyers ready for a viewing, 8 missing information, 6 requiring review, 6 without a matching apartment, 5 who fit but do not want a viewing yet and 5 who opt out. These are test quotas. They do not estimate how often those situations arise in Egypt.

[Buyer messages](cases.jsonl) and [answers](gold.jsonl) share a case ID. Each answer records eight cumulative fields and a supporting quote for every known value. Money is in whole EGP. A deadline before 2029 means December 31, 2028. A correction replaces the earlier value. An unsupported proposal, contradictory claim or opt-out leaves the last confirmed fields intact. Missing values are null. We score a definite installment and cadence again on later turns to catch forgotten facts.

The loader checks both file hashes after normalizing line endings. It rejects replay overlap and near duplicates at 90% token sequence similarity, masking numbers in longer messages. Keep the frozen files unchanged when improving the extractor. Use fresh cases for a future independent estimate.

## A missed clarification

In `mixed-24`, the buyer says “التجمع is my first choice. Quarterly payments من فضلك”. The district and payment frequency are clear. The buyer gives no installment amount. The initial rules baseline tries to parse an amount from the payment clause and rejects the whole turn. It routes the buyer to a consultant instead of asking for more information. The case stays in the published results.

## Run boundaries

Only buyer messages enter inference. The runner uses local, in-memory conversation state and the application’s inventory, evidence checks and routing logic. It does not send offers, reserve appointments or measure n8n delivery time. Live mode uses the configured provider. A run with no model response cannot establish live accuracy. Token totals are withheld if a request lacks usage data. A stop that skips inference consumes zero provider tokens.

## Release verification

Two sets answer different questions. The [development replay](../reports/recall_acceptance_replay.md) uses the same 100 conversations and Gemini 3.5 Flash-Lite responses as the [previous release](../reports/recall.md). The release policy was developed using these cases. The [separate evaluation](../reports/acceptance.md) uses [100 new scripts](acceptance/cases.jsonl) screened for near duplicates against 1,786 earlier conversations. Its 39 single-turn, 56 two-turn and five three-turn scripts contain 166 messages. Six opt-outs leave 160 distinct histories eligible for inference.

The [labels](acceptance/gold.jsonl) include 34 qualified buyers, 24 mandatory reviews, 20 buyers without an inventory match, ten requiring a question, six who want to wait and six who opt out. Eight buyers correct an earlier requirement. The model-backed policies share responses for the same history. All policies see the same scripted messages, even when their questions differ.

- [Paired final actions](../reports/acceptance_actions.csv) compare rules, strictly validated Gemini, Phase 21, the [previous hybrid](https://github.com/Zeyad-101/new-cairo-viewing-desk/commit/b1f4a9082573bf0a7da3b4a86ecb6ca477b2365e) and the release hybrid. Phase 20 is an extra historical control in the detailed report.
- [Turn history](../reports/acceptance_turns.csv) shows the questions and actions from each hybrid release.
- [Offline safety checks](../tests/test_acceptance_safety.py) run all 100 scripts under two simulated provider behaviors. One always reports uncertainty. The other returns known fields and omits extra conditions. These tests measure whether the verifier allows an unsafe action. They do not measure extraction accuracy.

### Verify the published results offline

Run after `uv sync --frozen` at the repository root.

```sh
uv run --frozen pytest -q tests/test_acceptance_safety.py tests/test_meaning_results.py tests/test_fieldwise_run.py tests/test_readiness_report.py
```

### Repeat the live comparison

Use a separate checkout. In the ignored `.env.live` file, set `MODEL_API_KEY` and `MODEL_URL` using the [Gemini settings](../docs/extraction.md#field-level-evidence-recovery). Only capture sends synthetic messages and consumes quota. A repeated capture resumes from its local checkpoints. New responses can change the result. The archived Python package is verified by digest before scoring.

```powershell
$env:MODEL_ID='gemini-3.5-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --acceptance --model $env:MODEL_ID --workers 1
uv run --frozen python -m evals.fieldwise_run report --acceptance --model $env:MODEL_ID
New-Item -ItemType Directory -Force dist | Out-Null
git archive --format=zip --output=dist/previous-b1f4a90.zip b1f4a90 src/desk
Expand-Archive dist/previous-b1f4a90.zip dist/previous-b1f4a90 -Force
$env:PYTHONPATH="dist/previous-b1f4a90/src;."
.venv/Scripts/python.exe -m scripts.compare_previous --acceptance
Remove-Item Env:PYTHONPATH
```

## Recovering missed buyers

Use commit `b1f4a90` for the commands in this section. The release runner writes a development replay for `--recall`.

The [development replay](../reports/followup_recall_replay.md) reuses the previous 100 conversations. Compare its decisions with the original [clarification report](../reports/followup.json) to trace the 19 missed buyers. The [new set](recall/cases.jsonl) was authored separately and screened against 1,686 earlier conversations. Its 35 single-turn, 62 two-turn and three three-turn scripts contain 168 buyer messages. Six opt-outs leave 162 distinct histories eligible for Gemini. Eight buyers revise an earlier requirement, four in each direction.

The [labels](recall/gold.jsonl) include 34 qualified buyers, 24 mandatory reviews, 20 buyers without a match, ten needing a question, six who fit but want to wait and six opt-outs. Seventeen mandatory reviews have all eight fields filled in. A complete profile can still carry an unsupported condition or a request for a video tour only.

The [decision CSV](../reports/recall_actions.csv) pairs rules, Gemini with strict validation, Phase 21, the previous release (`7303b7c`) and the recovery hybrid. The [turn history](../reports/recall_turns.csv) shows where the two releases diverge. The [report](../reports/recall.md) includes Phase 20 as an additional historical control. All policies see the same scripted messages. This tests how they interpret replies, leaving the effect of a different question on buyer behavior unmeasured.

Run `uv run --frozen pytest tests/test_meaning_results.py tests/test_fieldwise_run.py` to check the published results offline. To generate a new live comparison in a separate checkout, configure the ignored `.env.live` and run the following in PowerShell. Only capture consumes Gemini quota. New responses may differ. The archive check verifies the previous Python package before replaying it.

```powershell
$env:MODEL_ID='gemini-3.5-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --recall --model $env:MODEL_ID --workers 1
uv run --frozen python -m evals.fieldwise_run report --recall --model $env:MODEL_ID
New-Item -ItemType Directory -Force dist | Out-Null
git archive --format=zip --output=dist/previous-7303b7c.zip 7303b7c src/desk
Expand-Archive dist/previous-7303b7c.zip dist/previous-7303b7c -Force
$env:PYTHONPATH="dist/previous-7303b7c/src;."
.venv/Scripts/python.exe -m scripts.compare_previous --recall
```

## Clarification and review recovery

Use commit `7303b7c` for the commands in this section. The current runner writes a development replay for `--followup`.

The [first run](../reports/followup_first_actions.csv) predates the fix for stale values after explicit corrections. The commands below reproduce the corrected policy. Both runs used the same scripts, labels and model responses.

The [100 new scripts](followup/cases.jsonl) contain 159 Egyptian Arabic messages. An independent author screened for near duplicates against 1,586 previous conversations and verified the [labels](followup/gold.jsonl) against inventory. There are 43 single-turn inquiries, 55 two-turn exchanges and two three-turn exchanges. Six opt-outs leave 153 eligible histories. The 34 qualified buyers include four who explicitly correct an earlier limit or deadline. Fifteen of the 24 mandatory reviews have a complete profile and an additional condition the desk cannot resolve.

The [paired final decisions](../reports/followup_actions.csv) compare rules (`baseline`), strictly validated Gemini (`live`), Phase 21, the previous hybrid (`0c2c3dd`) and the clarification hybrid (`current`). The [full report](../reports/followup.md) includes Phase 20 as an additional control. The [turn history](../reports/followup_turns.csv) records both releases’ actions, question fields and clarification flags. Every policy receives the same scripted messages even when it asks a different question. The results measure routing on fixed replies. They cannot establish whether real buyers would respond.

A targeted clarification counts when the action is `ask` and the clarification flag is true. Standard questions about an absent field are tracked separately. A review exit requires a `review` on an earlier turn and a different final action. It counts as correct only if the final decision matches the label. Opt-outs are excluded from review exits. Avoiding review on the first turn is a different outcome. The [previous set](../reports/intent_followup_replay.md) informed development.

Verify published scores offline with `uv run --frozen pytest tests/test_meaning_results.py tests/test_fieldwise_run.py`. For a live comparison use a separate checkout with an ignored `.env.live` in PowerShell. Capture sends synthetic buyer histories to Gemini and consumes quota. Replay and reporting run locally. New responses can change the results.

```powershell
$env:MODEL_ID='gemini-3.5-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --followup --model $env:MODEL_ID --workers 1
uv run --frozen python -m evals.fieldwise_run report --followup --model $env:MODEL_ID
New-Item -ItemType Directory -Force dist | Out-Null
git archive --format=zip --output=dist/previous-0c2c3dd.zip 0c2c3dd src/desk
Expand-Archive dist/previous-0c2c3dd.zip dist/previous-0c2c3dd -Force
$env:PYTHONPATH="dist/previous-0c2c3dd/src;."
.venv/Scripts/python.exe -m scripts.compare_previous --followup
```

## AI-led verification and financial limits

To repeat this earlier experiment, use a separate checkout at `0c2c3dd`. The current `report --intent` command writes a development replay.

An independent author created [100 new Egyptian Arabic conversations](intent/cases.jsonl) by combining and shuffling synthetic phrases. There are 68 single messages, 30 two-turn exchanges and two three-turn exchanges. The author checked the [labels](intent/gold.jsonl) against inventory and screened for near duplicates across 1,486 earlier conversations. The [previous 100](../reports/meaning_intent_replay.md) informed development and are reported separately.

Of the 100 new buyers, 34 qualify, 24 need review, 20 have no matching unit, ten need a question, six decline a visit and six opt out. The no-match cases isolate price, deposit, installment, payment frequency, handover date and bedroom count. Some limits are exactly one pound below the requirement. The thresholds and phrasing are deliberately controlled, so these scores cannot estimate conversion rates.

The [paired final actions](../reports/intent_actions.csv) cover rules (`baseline`), strictly validated Gemini (`live`), Phase 21, the archived hybrid (`9b7b7b5`) and the AI-led hybrid (`current`). The [detailed report](../reports/intent.md) also shows Phase 20. The archived policy runs from a verified copy of its Python package. All policies use the same buyer histories, opt-out filter and inventory. The model-backed policies share replies when they request the same history.

The initial Gemini 3.1 Flash-Lite capture stopped at 28 of 128 eligible histories when its daily quota ran out. The fresh comparison uses a separate Gemini 3.5 Flash-Lite capture throughout. The older development replay still uses its original Gemini 3.1 Flash-Lite responses. Compare policies within each dataset.

To verify scores and affordability offline, run `uv run --frozen pytest tests/test_meaning_results.py tests/test_fieldwise_run.py`. To repeat the live benchmark in PowerShell, use a separate checkout with an ignored `.env.live`. Only capture sends synthetic messages to Gemini and consumes quota. Provider replies can change.

```powershell
$env:MODEL_ID='gemini-3.5-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --intent --model $env:MODEL_ID --workers 1
uv run --frozen python -m evals.fieldwise_run report --intent --model $env:MODEL_ID
New-Item -ItemType Directory -Force dist | Out-Null
git archive --format=zip --output=dist/previous-9b7b7b5.zip 9b7b7b5 src/desk
Expand-Archive dist/previous-9b7b7b5.zip dist/previous-9b7b7b5 -Force
$env:PYTHONPATH="dist/previous-9b7b7b5/src;."
.venv/Scripts/python.exe -m scripts.compare_previous --intent
```

## Semantic validation in Egyptian Arabic

The [100 synthetic conversations](meaning/cases.jsonl) include 64 single messages, 34 two-turn exchanges and two three-turn exchanges. An independent author combined phrases and conversation layouts, checked the [labels](meaning/gold.jsonl) against inventory and screened for near duplicates across 1,386 earlier scripts. The sample deliberately includes 34 qualified buyers, 24 mandatory reviews, 20 no-match cases, ten missing details, six declined viewings and six opt-outs. Eleven mandatory reviews contain all eight profile fields. This tests whether a condition outside the profile can still block a viewing.

The [paired decisions](../reports/meaning_actions.csv) align the rules (`baseline`), strictly validated Gemini (`live`), Phase 21, the archived field-level hybrid (`02b9610`) and the revised hybrid (`current`). The [full report](../reports/meaning.md) includes Phase 20 as a historical control. A false positive means a final ready decision on any of the 66 other inquiries. A buyer can add a condition after a previously valid request. For that reason the tests also compare every intermediate ready profile against the evidence available at that turn.

All policies use the same opt-out filter. During dataset review the original intake missed “مش عايز أي رسائل تاني”. The corrected rule suppresses that message before qualification. The initial capture had already scheduled the synthetic history. The comparison excludes that reply and retains all 100 conversations. The archive check verifies the earlier Python package before applying the shared intake filter. The [payment replay](../reports/payment_meaning_replay.md) uses earlier messages that informed development.

Run `uv run --frozen pytest tests/test_meaning_results.py tests/test_fieldwise_run.py` to verify the public results offline. To repeat the original live comparison, use a separate checkout at `9b7b7b5`, configure an ignored `.env.live` and use PowerShell. The current `report --meaning` command writes a development replay.

```powershell
$env:MODEL_ID='gemini-3.1-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --meaning --model $env:MODEL_ID --workers 1
uv run --frozen python -m evals.fieldwise_run report --meaning --model $env:MODEL_ID
New-Item -ItemType Directory -Force dist | Out-Null
git archive --format=zip --output=dist/previous-02b9610.zip 02b9610 src/desk
Expand-Archive dist/previous-02b9610.zip dist/previous-02b9610 -Force
$env:PYTHONPATH="dist/previous-02b9610/src;."
.venv/Scripts/python.exe -m scripts.compare_previous --meaning
```

## Payment limits in Egyptian Arabic

The [60 new scripts](payment/cases.jsonl) include 20 viewing-ready buyers, 14 mandatory reviews, 12 inquiries without an affordable match, six missing details, four buyers who decline a visit and four opt-outs. These are deliberately selected test cases. The [labels](payment/gold.jsonl) include cumulative values and supporting quotes. A false positive means marking any of the other 40 buyers ready on the final turn.

The [model comparison](../reports/payment.md) and [paired final actions](../reports/payment_actions.csv) use the same messages and inventory. The previous release comes from the archived Python package at `2d797b7`. The evaluator verifies its fingerprint before replaying the same Gemini replies. The [earlier 30 conversations](../reports/egyptian_payment_replay.md) are development data because two misses guided the change. Keep those results separate.

Check the public reports offline with `uv run --frozen pytest tests/test_payment_results.py tests/test_fieldwise_run.py tests/test_payment_recovery.py`. To repeat the original experiment in PowerShell, use a separate checkout at `02b9610` and configure your own ignored `.env.live`. The current `report --payment` writes a development replay.

```powershell
$env:MODEL_ID='gemini-3.1-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --payment --model $env:MODEL_ID --workers 1
uv run --frozen python -m evals.fieldwise_run report --payment --model $env:MODEL_ID
New-Item -ItemType Directory -Force dist | Out-Null
git archive --format=zip --output=dist/previous-2d797b7.zip 2d797b7 src/desk
Expand-Archive dist/previous-2d797b7.zip dist/previous-2d797b7 -Force
$env:PYTHONPATH="dist/previous-2d797b7/src;."
.venv/Scripts/python.exe -m scripts.compare_previous --payment
```

## Egyptian Arabic check

The [new set](egyptian/cases.jsonl) contains 30 synthetic inquiries written in Egyptian Arabic. An independent subagent checked the labels against inventory and screened for near duplicates among 1,296 prior conversations. Ten buyers qualify, eight need review, four have no matching listing, three need a question, two fit but decline a visit and three opt out. The distribution was chosen for testing.

The [report](../reports/egyptian.md) covers the rules, strictly validated Gemini and three hybrid policies. The [paired decisions](../reports/egyptian_actions.csv) add a replay of the exact field-level policy from [c5631a3](https://github.com/Zeyad-101/new-cairo-viewing-desk/commit/c5631a3f1aada8323ba790b365789424ab1f8256). All policies share the same inventory and fixed buyer messages. The model receives only buyer history. Reporting never calls the provider. This set was unseen until the first score. A [post-test safety change](../docs/evaluation-history.md) left all 30 decisions unchanged.

Run `uv run --frozen pytest tests/test_dialect.py tests/test_fieldwise_run.py tests/test_readiness_report.py` to check the published results offline. The current `report --egyptian` command writes a development replay. To reproduce the original experiment, use a separate checkout at `2d797b7` and a new PowerShell session. Capture consumes quota and resumes from private checkpoints. The final command verifies the archived package fingerprint before replay.

```powershell
$env:MODEL_ID='gemini-3.1-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --egyptian --model $env:MODEL_ID --workers 1
uv run --frozen python -m evals.fieldwise_run report --egyptian --model $env:MODEL_ID
New-Item -ItemType Directory -Force dist | Out-Null
git archive --format=zip --output=dist/previous-c5631a3.zip c5631a3 src/desk
Expand-Archive dist/previous-c5631a3.zip dist/previous-c5631a3 -Force
$env:PYTHONPATH="dist/previous-c5631a3/src;."
.venv/Scripts/python.exe -m scripts.compare_previous --egyptian
```

Older reports below describe previous releases. Rerunning a previous dataset with this version writes files ending in `_arabic_replay` to preserve the original scores.

## Generalization check

The [36 new conversations](transfer_check/cases.jsonl) were written independently and checked against 1,260 earlier scripts. Each language group has four viewing-ready buyers, three mandatory reviews, two buyers without a matching listing, one missing detail, one buyer without viewing intent and one opt-out. The messages were fixed before scoring. The comparison uses the same buyer turns even when a workflow would have asked a different question.

The [main report](../reports/transfer_check.md) compares the rules, Gemini with strict validation, the two earlier hybrids and the current field-level policy. The [paired decisions](../reports/transfer_check_actions.csv) also compare the previous release against the current one. A false positive is a final ready decision on any script labeled with another action. A clean run on this sample cannot establish a zero error rate on real inquiries.

To check the published scores offline, run `uv run --frozen pytest tests/test_fieldwise_run.py tests/test_readiness_report.py tests/test_transfer_check.py`. A new capture consumes quota and resumes private checkpoints. Only buyer messages go to Gemini.

```powershell
$env:MODEL_ID='gemini-3.1-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --transfer-check --model $env:MODEL_ID --workers 1
uv run --frozen python -m evals.fieldwise_run report --transfer-check --model $env:MODEL_ID
```

To replay [the previous release](https://github.com/Zeyad-101/new-cairo-viewing-desk/commit/bc17d11a67cdcaf3f6077b5fd72712b1e5b56d98) locally, use the same checkout and completed capture. The script verifies the archived Python modules before running them against the same inventory and cached proposals. Run the following in a new PowerShell session from the project root after `uv sync --frozen`.

```powershell
New-Item -ItemType Directory -Force dist | Out-Null
git archive --format=zip --output=dist/previous-bc17d11.zip bc17d11 src/desk
Expand-Archive dist/previous-bc17d11.zip dist/previous-bc17d11 -Force
$env:PYTHONPATH="dist/previous-bc17d11/src;."
.venv/Scripts/python.exe -m scripts.compare_previous
```

## Viewing readiness

The [60 original conversations](fieldwise_holdout/cases.jsonl) became development examples after the first failure analysis. The [first revision](../reports/readiness.md) then ran on 36 new conversations. Its 2/12 ready recall prompted further work on installment limits and joint viewing requests. The latest [60-case replay](../reports/fieldwise_holdout_replay.md) and [36-case replay](../reports/readiness_replay.md) reuse the original Gemini responses.

Only the [24 confirmation conversations](confirmation/cases.jsonl) were held back from both rounds of development. Each language group has three ready buyers and one example of each other action. A separate agent checked the labels against inventory and screened the scripts for overlap with all 1,236 earlier conversations. The model saw buyer messages only. All model-backed policies used the same response for each shared history. The [comparison](../reports/confirmation.md) measures the complete workflows, including their different validators.

Verify the public scores offline with `uv run --frozen pytest tests/test_fieldwise_run.py tests/test_readiness_report.py`. To collect new responses, use the private model configuration below. Capture consumes quota and resumes from private checkpoints. Reporting writes the public predictions and Markdown summary.

```powershell
$env:MODEL_ID='gemini-3.1-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --confirmation --model $env:MODEL_ID --workers 1
uv run --frozen python -m evals.fieldwise_run report --confirmation --model $env:MODEL_ID
```

The 24 conversations are now development data. The [earlier replay](../reports/confirmation_development.md) uses the original model responses. Those historical development reports end in `_development`.

## Phase 22 field-level evidence recovery

We used two independent sets of 60 buyers. Each includes 20 buyers per language group and 45 multi-turn conversations. We checked overlap across all 1,200 scripts, including 1,080 from earlier phases, and reviewed each set of labels before scoring.

The [first set](fieldwise/cases.jsonl) exposed field losses in the first implementation. Its [historical scores](../reports/fieldwise.json) preserve that version's predictions. The revised implementation used a separate [holdout](fieldwise_holdout/cases.jsonl) with 108 buyer messages. The [holdout report](../reports/fieldwise_holdout.md) records the original Phase 22 comparison. The two runs use different scripts, so compare policies within each run.

After the first holdout score, a separate safety review found that a rejected district could qualify a buyer. We added eight regression cases, tightened the housing checks and replayed the identical saved responses. The broader safeguard reduced correct field observations from 442 to 440 out of 548. One more conversation entered review before its last turn. Final action accuracy stayed at 20 out of 60. The published holdout results include this safety revision.

The [comparison](../reports/fieldwise.md) counts a known field once per turn, including turns held for review. If a buyer gives the same deposit on three turns, that value contributes three observations. A gain means Phase 22 retained the right value where Phase 21 missed it. A loss means the reverse. A wrong value disagrees with a known label. An unsupported value fills a field that the label leaves open. Read these alongside final decisions and required reviews.

The benchmark replays the same Gemini responses across all model-backed policies. Phase 21 is rerun on these scripts with the same model. Its earlier published score came from a different sample and model. Scripts follow a fixed sequence even if a policy asks a different question.

Verify both sets of public scores offline with `uv run --frozen pytest tests/test_fieldwise_run.py`. To collect another sample on the holdout with private credentials in `.env.live`, use PowerShell. Capture uses provider quota and resumes private checkpoints by dataset and model. Reporting runs offline. Omitting `--holdout` runs the current policy on the first set and writes a separate replay report.

```powershell
$env:MODEL_ID='gemini-3.1-flash-lite'
uv run --frozen --env-file .env.live python -m evals.fieldwise_run capture --holdout --model $env:MODEL_ID --workers 3
uv run --frozen python -m evals.fieldwise_run report --holdout --model $env:MODEL_ID
```

The report command requires all eligible turns by default. For interrupted collection, append `--complete-only` to include only complete scripts. A partial sample depends on capture order.

## Phase 21 conversation state and review recovery

The [frozen dataset](stateful/cases.jsonl) contains 60 conversations and 122 turns, including 51 multi-turn scripts. The [labels](stateful/gold.jsonl) were reviewed before scoring. The overlap test covers 1,080 scripts including the 60 new cases.

**The [published comparison](../reports/stateful.md) covers 32 complete conversations.** Gemini reached its daily quota after 63 of 116 eligible histories. The 66 turns in the scored sample come from 12 English, 10 Egyptian Arabic and 10 mixed scripts. Eligibility depends on checkpoint presence and opt-out handling, independently of the model's predictions. We exclude an entire script if any eligible history lacks a checkpoint. All five policies see the same fixed messages. The remaining 28 conversations contribute no scores.

The first table tracks review at any earlier turn and counts each conversation once, excluding opt-outs. The later recovery measure starts with the narrower group that entered review on the first turn and should leave it. The comparison against Phase 20 uses final actions across the whole sample. A policy can avoid a review without recovering from one.

Run `uv run --frozen pytest tests/test_stateful_run.py` to verify the published scores offline. The [public predictions](../reports/stateful.json) omit raw provider responses. To collect a new sample or resume private checkpoints, use PowerShell with credentials in `.env.live`. Capture uses provider quota. Reporting runs offline.

```powershell
$env:MODEL_ID='gemini-3.5-flash-lite'
uv run --frozen --env-file .env.live python -m evals.stateful_run capture --workers 3
uv run --frozen python -m evals.stateful_run report
```

By default, reporting requires the entire dataset. For an interrupted run, `uv run --frozen python -m evals.stateful_run report --complete-only` writes a labeled subset using all fully captured conversations available at that point. A different checkpoint set may produce a different sample.

## Phase 20 selective clarification

The [frozen scripts](selective/cases.jsonl) include 20 Egyptian Arabic, 20 English and 20 mixed conversations. Of 60 buyers, 42 speak more than once. The [labels](selective/gold.jsonl) cover 105 turns. We checked overlap with 1,020 earlier scripts and used earlier cases for development. Each policy receives the same scripted buyer messages even when its previous question differed. This measures how well the workflow interprets those replies. It cannot establish how often real buyers would answer.

The [report](../reports/selective.md) compares rules, strict Gemini and three hybrid policies. Phase 17 supplies the reference set of reviews. Check correct and incorrect exits, new reviews, and how many required reviews remain. A correct final action can still hide a wrong field or follow-up question. Review these separately in the [turn predictions](../reports/selective.json).

To verify published scores offline, run `uv run --frozen pytest tests/test_selective_run.py`. To collect a new sample in a clean checkout, configure private credentials in `.env.live` and run these PowerShell commands. Capture incurs provider usage for both prompts. A repeat resumes the private checkpoints. Reporting replays them offline.

```powershell
$env:MODEL_ID='gemini-3.5-flash-lite'
uv run --frozen --env-file .env.live python -m evals.selective_run capture --workers 3
uv run --frozen python -m evals.selective_run report
```

## Phase 19 adaptive routing

The new [60 conversations](adaptive/cases.jsonl) contain 106 buyer turns. Forty-three scripts have multiple turns. English, Egyptian Arabic and mixed conversations each account for 20 scripts. A separate reviewer checked all 538 cumulative evidence labels. The overlap and inventory tests cover the new set and 900 earlier conversations.

### Calibration before evaluation

The [calibration script](calibrate.py) replayed the standard Phase 17 extractor on the Phase 16–18 datasets. It measured 278 ordinary primary replies before profile merging. Local answers, targeted follow-ups, generated clarification prompts and calls without a response were excluded. A successful proposal contains at least one verified decision field, matches the cumulative labels for every proposed decision value and captures every newly supplied or changed decision field. Visit scheduling preferences are outside this target.

| First-pass evidence | Historical successes | Smoothed forecast |
|---|---:|---:|
| Complete | 123/123 | 99.2% |
| Partial | 66/125 | 52.8% |
| Empty | 0/30 | 3.1% |

The forecast for a group is (successes + 1) / (observations + 2). This keeps the estimate away from absolute certainty. The [public artifact](../data/calibration.json) stores historical counts and input hashes. With the private historical checkpoints available, `uv run --frozen python -m evals.calibrate` rebuilds it offline.

The 85% threshold separates partial and empty proposals from complete ones. It is a policy choice, fixed before scoring. We also check whether an explicit answer needs a link to a deferred decision. A second interpretation must preserve the primary evidence and pass the applicable checks. This threshold never decides whether a buyer is ready.

The [benchmark](../reports/adaptive.md) reports the mean squared probability error (Brier score) against a constant 67.9% historical forecast. Expected calibration error is the observation-weighted absolute gap between predicted and observed success rates in the three groups. Lower values are better for both measures. The empty group always fails by definition. These metrics measure evidence quality and should be read separately from the final action counts.

### Fresh results

Phase 17 and Phase 19 agreed on 57 of 60 final actions. Both were correct on 29 conversations and wrong on 28. Phase 19 correctly changed one review to a follow-up question. It also sent one viewing-ready buyer and one buyer who needed nurturing to review. It recovered none of its 11 eligible initial reviews.

The first-pass evidence forecast scored 0.0848 on the Brier metric, compared with 0.1997 for the smoothed historical rate. Expected calibration error was 0.8 percentage points on this sample of 100 turns. The score measures extraction quality. Only one of 33 additional model calls supplied an accepted result. The additional calls cost 30,704 tokens on final attempts.

The routing policy and calibration counts were frozen before scoring. No changes were fitted to the fresh results. The buyer replies are scripted, so this test cannot show how real buyers would react to the questions.

### Reproducing the comparison

Verify the public metrics offline with `uv run --frozen pytest tests/test_adaptive_run.py tests/test_calibration.py`. The [redacted predictions](../reports/adaptive.json) contain both the pre-fallback estimates and the final decisions. To collect new paid samples in a clean checkout with private credentials, use PowerShell.

```powershell
$env:MODEL_ID = "gemini-3.5-flash-lite"
uv run --frozen --env-file .env.live python -m evals.adaptive_run capture --workers 3
uv run --frozen python -m evals.adaptive_run report
```

Both prompts run on every eligible history for a paired comparison. Each policy consumes only the responses it requests. Gemini with strict validation and Phase 17 share the standard responses. Phase 18 uses the semantic responses. Phase 19 can use both. Token totals cover final attempts and exclude retries. The capture command resumes each prompt independently. Keep raw checkpoints private.

## Phase 18 semantic qualification

An independent author created [60 synthetic conversations](semantic/cases.jsonl) with 104 buyer turns, including 42 multi-turn scripts. Each language group has 20 conversations. The overlap check covered all 900 scripts. Before scoring, a separate label audit removed one unconfirmed down payment from script 052. The buyer had asked about the required deposit. The message and expected final action stayed unchanged.

Both prompts ran on the same 98 eligible buyer histories using Gemini 3.5 Flash-Lite. The standard prompt took 116 attempts and the semantic prompt took 118, including retries. Rules ran offline. Strict Gemini and Phase 17 read the standard responses, while Phase 18 read the semantic responses. These results measure the joint effect of prompt and policy changes. They cannot isolate prompt quality or predict how a buyer would respond to different questions.

### Where the policies differed

| Paired final decisions | Conversations |
|---|---:|
| Both correct | 21 |
| Phase 17 alone correct | 11 |
| Phase 18 alone correct | 3 |
| Both wrong | 25 |

All eleven regressions ended in review. Nine involved an incomplete turn and two involved a rejected response. Phase 18 recovered 1 of its 15 eligible initial reviews. Phase 17 recovered 0 of 17. Those denominators differ. On the same 17 cases initially held by Phase 17, Phase 18 got three final actions right, including cases where it avoided review.

No scripts were used to tune the policy after scoring. An independent reviewer found an additional safety issue with attached location restrictions using separate examples. The resulting guard changed zero decisions across all 104 turns. The [report](../reports/semantic.md) uses the release code fingerprint.

### Reproduce the comparison

Run `uv run --frozen pytest tests/test_semantic_run.py` to recompute the published scores from [redacted predictions](../reports/semantic.json) without credentials. To collect two new paid samples in a clean checkout, configure the private provider settings and run these commands in PowerShell.

```powershell
$env:MODEL_ID = "gemini-3.5-flash-lite"
uv run --frozen --env-file .env.live python -m evals.semantic_run capture --workers 3
uv run --frozen python -m evals.semantic_run report
```

The capture command resumes each prompt independently. Keep raw checkpoints private. The report command requires both captures to be complete. New provider runs can produce different predictions.

## Phase 17 conversational reasoning

An independent author prepared [60 scripts](reasoning/cases.jsonl) with 109 buyer turns and 47 multi-turn conversations. Each language group has 20 scripts. The dataset passed overlap checks against the 780 earlier conversations. A separate review checked the labels and inventory decisions.

All three model-backed policies used the same Gemini 3.5 Flash-Lite response for each requested history. The strict pipeline validates the whole extraction. Both hybrids use field-level checks. Phase 17 additionally checks whether the proposed facts explain every clause around one open question or deferred requirement. The rules baseline runs locally. The scripts stay fixed even if the questions differ, so they cannot measure how real buyers would respond.

The [first run](../reports/reasoning-initial.md) recorded 105 eligible histories in 133 attempts. The two hybrids tied at 24/60, and neither recovered an eligible initial review. Every pipeline missed opt-outs 052 and 055. After inspecting those two scripts and errors in scripts 001–010, 021–030 and 041–050, I updated Arabic suppression and the handling of deferred decisions and installment questions.

For the [release replay](../reports/reasoning.md), the revised intake rule suppressed both missed stop messages before inference. The other 103 histories reused the original responses. No calls were repeated. The new policy changed five additional final actions, all correctly, on scripts 004, 010, 021, 042 and 050. All seven gains occurred on inspected examples. The replay measures regression coverage. Generalization is still unproven.

Of 21 eligible initial Phase 16 reviews, Phase 17 got four final actions right. That measure includes avoiding a review altogether. Phase 17 recovered three of its own 20 eligible initial reviews. A later turn counts as recovery only if the final action matches the label. Cases labeled review or stopped are excluded.

Run `uv run --frozen pytest tests/test_generalization_report.py` to verify the published metrics without model access. To run a new paid comparison in a clean checkout, configure the private provider settings and use PowerShell.

```powershell
$env:MODEL_ID = "gemini-3.5-flash-lite"
uv run --frozen --env-file .env.live python -m evals.generalization_run capture --reasoning --workers 3
uv run --frozen python -m evals.generalization_run report --reasoning
```

Keep raw responses private. The capture command resumes from its local checkpoint. A fresh provider run can return different predictions.

## Phase 16 clarification and recovery

The [60 scripts](clarification/cases.jsonl) contain 115 buyer turns, including 48 multi-turn conversations. Before scoring, a label audit corrected the cumulative payment frequency on two turns of script 010. The messages, target action and model inputs stayed the same. The suite checks overlap against all 720 earlier scripts.

Rules ran offline. Strict Gemini, Phase 15 and Phase 16 shared a capture of 109 histories from Gemini 3.5 Flash-Lite. There were 127 attempts including retries. Each policy selects which histories it needs. A fixed script cannot show how a real buyer would respond to different questions.

The [initial report](../reports/clarification-initial.md) preserves the first predictions. We recomputed clarification success from those predictions after fixing how the scorer handles explicit nulls. A success requires a previously unknown value to match the next turn’s label without a review or stop. An installment requires both a limit and a frequency.

| Correct final actions | Scripts 1–30 | Scripts 31–60 |
|---|---:|---:|
| Rules | 8 | 10 |
| Strict Gemini | 6 | 8 |
| Phase 15 | 15 | 10 |
| Phase 16 initial | 16 | 12 |
| Phase 16 release | 19 | 12 |

Only scripts 1–30 were inspected for follow-up development. Aggregate results were already known for the full set. The [release replay](../reports/clarification.md) resolved 9/11 targeted questions and got 8/33 of Phase 15’s initial review cases right. That includes avoiding review. Among the release policy’s own eligible holds, only 1/22 recovered.

Run `uv run --frozen pytest tests/test_generalization_report.py` to verify the published scores without credentials. To collect a new paid sample, configure the private provider settings and run `uv run --frozen --env-file .env.live python -m evals.generalization_run capture --clarification --workers 3` in a clean checkout. Then run `uv run --frozen python -m evals.generalization_run report --clarification` to score the local capture. Keep raw captures private. A new model run can give different results.

## Phase 15 risk-based validation

An independent author prepared 60 new synthetic scripts with 107 buyer turns using the schema and inventory. A second reviewer checked the labels and the inventory calculations before scoring. The scripts passed overlap checks against 660 earlier conversations. Each language group has 20 cases with the same action quotas as Phase 14. Only two cases contain explicit revisions. These fixed scripts measure the software on this sample and cannot predict sales conversion.

The [fresh run](../reports/risk-initial.md) used 102 individually captured Gemini histories. Each model-backed pipeline received the same reply for a given history. Rules ran offline. Strict Gemini used the existing whole-message validator. Phase 14 used local extraction first. Phase 15 used the model first after intake and contextual replies, then validated the proposed fields separately. The shared review comparison counts correct final decisions on Phase 14’s initial reviews, including cases Phase 15 never held.

One opt-out used the plural courtesy phrase “بعد إذنكم”. The [release replay](../reports/risk.md) applied the updated intake rule and additional safeguards for objections and third-party amounts. It reused 101 eligible replies without sending new requests. The opt-out accounts for the one extra correct decision in each pipeline. Both runs include all 60 cases. The [field audit](../reports/risk-proposals.md) compares proposals and profile updates on newly introduced or changed values. The main benchmark also scores retained values on subsequent turns.

To repeat with your own private credentials, configure the Google endpoint and key in `.env.live`. Capture may incur charges. Repeating the command resumes a partial capture. New model responses can differ from the published run. Report and audit commands use private checkpoints and overwrite the local release reports.

```powershell
$env:MODEL_ID = "gemini-3.5-flash-lite"
uv run --frozen --env-file .env.live python -m evals.generalization_run capture --risk --workers 3
uv run --frozen python -m evals.generalization_run report --risk
uv run --frozen python -m scripts.proposal_audit --risk
```

To verify the published routes and field totals offline, run `uv run --frozen pytest -q tests/test_generalization_report.py tests/test_proposal_audit.py`. The raw suggestion counts require the private responses.

## Phase 14 generalization and transfer

Two independent authors each wrote 60 synthetic inquiries, 20 per language group. Each group contains five viewing-ready buyers, four who need a question, three nurture cases, three with no match, three requiring review and two opt-outs. The tests check overlap against earlier scripts, verify inventory decisions and recompute metrics from public predictions.

The [first run](../reports/generalization.md) used the previous prompt. Its author saw part of the qualification module while locating the decision function. That run exposed three missed opt-outs and weak financial extraction. We kept those scores, fixed the three intake patterns and added a coverage verdict to the prompt. A second author created the [transfer set](transfer) without reading the extraction code or seeing predictions. We froze the scripts before capture and finished the validator using separate examples before scoring.

Each eligible history went individually to Gemini. The provider saw buyer text only. Strict Gemini, the Phase 13 validator and the Phase 14 hybrid shared identical captured replies whenever they requested the same history. The controls consume the facts alone. Only Phase 14 uses the extra verdict. All modes share intake and inventory. The Phase 13 column measures the previous validator under the same prompt and intake policy as its peers. Rules run offline.

Compare modes within each report. The two sets differ in wording and turn count, so changes across reports cannot isolate the prompt effect. The buyer follows a fixed script even when the system asks a different question. The common review row uses the same eligible conversations across all modes.

The [first transfer run](../reports/transfer-initial.md) used 105 histories. After scoring, we inspected two missed opt-outs, expanded suppression, retained more independently supported fields under review and strengthened the check for disputed budgets. The [revised replay](../reports/transfer.md) reused 103 eligible histories from that capture. All 60 conversations remain in the denominator. This is a regression check on seen data. The [proposal audit](../reports/proposal-audit.md) separately measures what Gemini offered before Midan applied its checks.

Run the [transfer comparison](../reports/transfer.md) with an endpoint and key in an ignored local environment file. Capture can incur charges. Resume with the same command after a rate limit. The report step uses private local checkpoints. A new capture can give different predictions.

```powershell
$env:MODEL_ID = "gemini-3.5-flash-lite"
uv run --frozen --env-file .env.live python -m evals.generalization_run capture --transfer --workers 3
uv run --frozen python -m evals.generalization_run report --transfer
uv run --frozen python -m scripts.proposal_audit
uv run --frozen pytest -q tests/test_generalization_report.py tests/test_proposal_audit.py
```

The final test command runs independently without a key or private files. The original generalization report preserves the pre-fix opt-out policy and code digest. Regenerating it with current code changes the experiment.

## Fresh qualification challenge

The [three-way report](../reports/challenge.md) uses 120 new synthetic conversations with 201 buyer turns.
Each language group contains 10 ready buyers, 8 who need a question, 6 reviews, 6 without a match,
5 for nurture and 5 opt-outs. Some situations recur across languages. A separate reviewer checked
the [labels](challenge/gold.jsonl) before the live run. The loader verifies hashes and tests check for
overlap with the original benchmark. The model receives only the extraction instructions and buyer messages.

The first comparison preserves the original stop detector, including its misses.
Only use these scripts with the frozen synthetic inputs. The application uses the updated detector.
The report shows a separate replay after that change. Keep both sets frozen and use new cases for
future estimates of performance on unseen language.

To check the published results offline, run `uv run --frozen pytest tests/test_challenge.py`.
To repeat the provider experiment, put the following in a private, ignored `.env.live` and supply a Gemini key.

```dotenv
MODEL_URL=https://generativelanguage.googleapis.com/v1beta/openai/chat/completions
MODEL_ID=gemini-3.1-flash-lite
MODEL_API_KEY=
```

```powershell
uv run --frozen --env-file .env.live python -m evals.capture
uv run --frozen python -m evals.challenge_report
```

The first command can incur charges. It checkpoints each unique history under `reports/.captures/`.
Repeat it to resume after a quota interruption. Keep that directory private. The second command runs
offline and rewrites the published results. Both model pipelines use the same response whenever they
request the same history. Their token counts overlap and should not be added to estimate a bill.
Fresh provider responses and timings can vary.

## Review recovery

The [recovery benchmark](../reports/recovery.md) uses a third set of 120 synthetic buyers across 220 turns. Each language group has the same action counts as the previous challenge. Independent review covered the cumulative labels and inventory thresholds. We shuffled IDs before capture and checked for near duplicates against both earlier sets. One short opt-out in `recovery-063` shares its first six words with `challenge-en-13`. This is a controlled language test. It cannot establish real-world conversion or opt-out reliability.

Run the offline checks with `uv run --frozen pytest tests/test_recovery_report.py`. To repeat the experiment, use the private environment file described above with `MODEL_ID=gemini-3.5-flash-lite`.

```powershell
uv run --frozen --env-file .env.live python -m evals.recovery_run capture --model gemini-3.5-flash-lite
uv run --frozen python -m evals.recovery_run report --model gemini-3.5-flash-lite
```

Capture can incur charges. Repeat the first command to resume with the same model and private checkpoints. The second command runs offline. It compares the original rules, Gemini with strict validation and the new hybrid. It also replays the previous hybrid with the same stop policy, buyer messages and provider replies. This isolates the pipeline change from differences between datasets and models. The initial 3.1 Flash-Lite capture hit its daily quota and was excluded from this comparison.

The [first pass](https://github.com/Zeyad-101/new-cairo-viewing-desk/blob/7587c49116e81a0b1dcf06463b41c751dbe118b7/reports/recovery.md) requested 209 distinct histories and received 208 usable replies. One provider failure remains in the scores. After inspecting the results, we adjusted clarification, language and opt-out handling. The current report reuses only the 205 eligible histories under the revised stop policy. Four additional synthetic opt-outs now stay local. Use fresh data for a new estimate of generalization.

Inspect [turn-level predictions](../reports/recovery.json) for the confirmed fields and routing history. Recovery measures correct final decisions after an initial review, excluding cases that should end in review or stop. The eligible cases can differ by pipeline. No consultant interventions are simulated.

## Dialogue benchmark

The published run is **interim**. Before the opt-out fix, the 108 complete conversations scored 30 correct actions for rules, 27 for Gemini, 29 for the prior hybrid and 31 for the dialogue hybrid. The shared detector missed three opt-outs in this subset and four across the full dataset. We expanded the detector for Egyptian Arabic contact requests and English offers, then reused only cached responses whose histories were still eligible. The updated detector recognized 15/15 in the full set. This is a regression check after inspecting failures.

The quota stopped capture at 235 of 261 histories. After filtering, 232 of 257 remained available. Two belong to unfinished conversations. The interim report uses 230 histories and omits all 12 unfinished conversations. To score a partial cache explicitly, use `uv run --frozen python -m evals.dialogue_run report --interim`. The standard report command requires complete coverage.

The [dialogue report](../reports/dialogue.md) uses 120 new synthetic inquiries and 272 buyer turns. Each language has 40 inquiries with the same expected action counts as the preceding benchmarks. Reviewers checked the cumulative labels and clarified two Arabic messages before freezing the files. The offline tests check the inventory decisions and look for near duplicates across all four datasets.

The buyer scripts include short replies written for the intended sequence of questions. Each pipeline sees exactly the same buyer turns, even if it asks another question or enters review. The evaluation assumes each generated question is delivered before the next turn. It cannot measure how real buyers would respond. The worker tests cover bursts of messages where an older question is suppressed.

Rules use local extraction. Gemini proposes facts from buyer messages with the existing strict validator. The Phase 11 hybrid keeps independently supported fields. The dialogue hybrid also checks the last question before interpreting a short reply. All model paths use the same cached response when they request the same history. The comparison measures the complete workflows, including validation. It does not isolate the model's conversational ability.

Check the public results offline with `uv run --frozen pytest tests/test_dialogue_report.py`. To repeat the provider run, set `MODEL_ID=gemini-3.5-flash-lite` in the private environment file described above.

```powershell
uv run --frozen --env-file .env.live python -m evals.dialogue_run capture
uv run --frozen python -m evals.dialogue_run report
```

The first command can incur charges. It stores private responses in `reports/.captures/dialogue/` and resumes from the same cache if interrupted. The second runs offline and publishes [typed predictions](../reports/dialogue.json) and summary metrics. Provider replies and timing can vary between captures.

## Qualification and review recovery

The [60 buyer scripts](qualification/cases.jsonl) contain 148 turns. Each language group has 20 inquiries covering five ready, four ask, three review, three no-match, three nurture and two stopped outcomes. An independent reviewer checked the cumulative labels against the synthetic inventory. Two short replies in cases 038 and 044 assume a preceding viewing question. Every pipeline receives the same fixed messages even when it asks a different question. We checked for overlap with all 480 earlier conversations.

### What changed after the first run

The [initial comparison](../reports/qualification-initial.md) was the first evaluation on these scripts. Phase 13 and Phase 12 each got 15 decisions right. Both missed all 15 ready buyers. After seeing those totals we inspected cases 001–030, extended support for conversational phrasing and corrected one missed opt-out. We left the scripts and labels unchanged.

The [revised comparison](../reports/qualification.md) shows the full replay and a separate check on cases 031–060. The split was chosen after the first run. It was never a second independent dataset. This second half had nine ready buyers and the first had six. The improvement on the first half did not carry over to the second. On either half, the model-assisted results measure extraction plus validation and routing.

Recovery requires a correct final decision after an initial review. Single-turn scripts and expected reviews or stops are excluded. The report also holds the Phase 12 cohort fixed to show when the new workflow avoids a review altogether. Exact installment scoring requires both the amount and frequency on each labeled turn.

### Provider calls

An individual Gemini 3.5 Flash run hit quota after 10 histories. Those responses are excluded. We sent the 143 original eligible histories in eight groups with the same extraction instructions and an index for each buyer. No group included two histories from the same buyer. Gemini 3.7 Flash returned the first seven groups (126 histories). Its daily quota prevented the last group, so Gemini 3 Flash Preview processed the remaining 17. Grouping may affect the model's answers. Aggregate tokens include completed group responses only and do not represent total spending.

We discarded the newly suppressed opt-out history before scoring the revised 142 histories. The same response is available to all pipelines for a given history. The 3.7-only row excludes entire scripts that required a Preview response. A local decision needs no provider call. The reports contain typed predictions and group numbers. API keys and raw responses stay private.

### Verification

Run `uv run --frozen pytest tests/test_qualification_report.py tests/test_grouped.py` to verify scores, group membership, dataset hashes and coverage offline. The [initial predictions](../reports/qualification-initial.json) and [revised predictions](../reports/qualification.json) are both included.

To collect new responses using the current opt-out policy, configure the endpoint and key in the private environment file. These requests may incur charges. The provider models and quotas available to an account may change.

```powershell
$env:MODEL_ID = "gemini-3.7-flash"
uv run --frozen --env-file .env.live python -m evals.grouped --only 1 2 3 4 5 6 7
$env:MODEL_ID = "gemini-3-flash-preview"
uv run --frozen --env-file .env.live python -m evals.grouped --only 8
uv run --frozen python -m evals.dialogue_run report --qualification --grouped --last-model gemini-3-flash-preview
```

These commands resume private checkpoints and replace the revised report. The current detector skips the newly recognized opt-out before grouping, so fresh groups will differ from the original ones. Use `--original-groups` on the report command only when replaying the original private checkpoints. This reconstructs their order from the first run's request flags and removes the suppressed history before scoring.
