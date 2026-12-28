# Midan · New Cairo viewing desk

A buyer can afford an apartment priced at EGP 9.8 million on a 32-quarter payment plan. Shorten the plan by a year and the same apartment costs EGP 35,000 more per quarter than the buyer can pay.

Midan helps a property consultant spot that difference before offering a viewing. It takes inquiries in Egyptian Arabic, English and a mix of both, keeps the buyer’s words beside each constraint, and reserves a time only after the consultant and buyer agree.

[Watch the two-minute walkthrough](docs/media/viewing.mp4) · [Try the Arabic inquiry](docs/demo.md) · [Read the evaluation](reports/evaluation.md)

![Midan comparing quarterly payments alongside the buyer’s original Arabic messages](docs/media/desk.png)

## The decision

> بدور على شقة غرفتين في التجمع، آخري ١٠ مليون ومعايا مليون مقدم. الاستلام قبل ٢٠٢٩. ينفع أعاين السبت؟

The buyer wants two bedrooms in the Fifth Settlement, a total price up to EGP 10 million, EGP 1 million down and delivery before 2029. They ask about a Saturday visit. One piece is missing. How much can they pay each month or quarter?

> ٢٨٠ ألف كل ٣ شهور بالكتير.

That means at most EGP 280,000 every three months. Both apartments require EGP 980,000 down. The remaining EGP 8,820,000 leads to two different decisions.

| Apartment | Payment schedule | Difference from buyer limit | Decision |
|---|---:|---:|---|
| A | 32 × EGP 275,625 | EGP 4,375 under | Offer a viewing |
| B | 28 × EGP 315,000 | EGP 35,000 over | Exclude |

The [December 2026 New Cairo report](https://arabianestate.com/en/market-report/area/new-cairo) from Arabian Estate gives context for the price range. The [research notes](docs/research/new-cairo.md) explain the assumptions. All properties, inquiries, schedules and appointments here are synthetic. A completed demo booking tests the software and tells us nothing about sales conversion.

## Run locally

Install Git, [uv](https://docs.astral.sh/uv/) and Docker with Compose v2. Start Docker with Linux containers enabled. The project pins Python 3.12.

```powershell
git clone https://github.com/Zeyad-101/new-cairo-viewing-desk.git
cd new-cairo-viewing-desk
uv sync --frozen
uv run --frozen python scripts/bootstrap.py
```

Open [Midan](http://127.0.0.1:18080/), choose **Open consultant inbox**, then **Load examples**. Select **NC-104** to compare payments. To follow the entire workflow, choose **New inquiry** and send the suggested Arabic messages.

Setup creates private local secrets, migrates PostgreSQL, seeds two Saturdays of viewing times and publishes three workflows. The [n8n editor](http://127.0.0.1:15678/) can prompt for a local owner account. You can use the demo without opening it. Keep the stack on loopback. Anyone on this workstation can assume either demo role.

**Default mode** `EXTRACT_MODE=replay` uses exact, prerecorded inputs. A different message goes to review. [Hybrid mode](docs/extraction.md#hybrid-qualification) tries local rules first and asks the model for unresolved details. Live mode sends every eligible turn to the model. Both can incur charges. The demo keeps buyer replies and appointments local.

## How an inquiry moves

```mermaid
flowchart LR
    Buyer[Buyer simulator] -->|Inquiry| Relay[FastAPI relay]
    Relay --> Hook[n8n webhook]
    Hook -->|Store once| API[FastAPI]
    Hook -->|Drain after receipt| API
    Timer[n8n schedules] -->|Recovery and reminders| API
    API --> Worker[Python worker]
    Worker -->|Proposed facts| Check[Evidence validation]
    Check --> Rules[Payment and eligibility rules]
    Rules --> Desk[Consultant desk]
    Desk -->|Approved times| Buyer
    Buyer -->|Choose a slot| API
    API <--> DB[(PostgreSQL)]
    Worker <--> DB
```

- [Intake](workflows/intake.json) authenticates the request and retries temporary failures with the same event ID. The receipt acknowledges storage. Qualification can finish later.
- [Recovery](workflows/drain.json) checks queued work and expired claims every minute. [Reminders](workflows/reminders.json) recheck unanswered questions every 15 minutes after a 24-hour wait. A stop request suppresses further replies.
- [Extraction](src/desk/extract.py) proposes facts with source quotes. [Validation](src/desk/fields.py) checks those quotes. [Payment calculations](src/desk/match.py) use whole EGP and require matching payment frequencies. Ambiguous evidence needs a consultant.
- [Booking](src/desk/visits.py) checks the approved conversation revision. Two buyers can receive the same option. Only one can reserve it. Retrying the same selection returns its original receipt.

## Evaluation

### Which details can a consultant keep when a buyer's reply is unclear?

A buyer answers a budget question with “10m. 1m down. Must include parking.” Phase 22 records the two amounts with their source quotes and leaves parking for the consultant. The payment evidence survives even though the conversation stays in review.

**Phase 22 remains opt-in.** On the [independent holdout](reports/fieldwise_holdout.md), it got 46 of 51 installment amounts and frequencies right, up from 35 for Phase 21. It also sent three more buyers to review and missed every viewing-ready buyer. Phase 20 retained the most correct fields and tied Phase 21 for the best final decisions in this comparison.

| Policy | Correct fields across turns | Correct final actions | Reviews | Ready buyers identified |
| --- | ---: | ---: | ---: | ---: |
| Rules | 190/548 | 16/60 | 36 | 0/15 |
| Gemini with strict validation | 70/548 | 16/60 | 51 | 0/15 |
| Phase 20 | 486/548 | 23/60 | 46 | 1/15 |
| Phase 21 | 428/548 | 23/60 | 46 | 1/15 |
| Phase 22 | 440/548 | 20/60 | 49 | 0/15 |

The [first run](reports/fieldwise.md) exposed a problem with checking the same information twice. A second parser discarded district and bedroom evidence that had passed the housing checks. We revised that path and evaluated it on 60 different synthetic conversations. Phase 22 gained 62 correct field observations and lost 50 against Phase 21 on those new scripts. None of the 25 conversations that went into review before the final turn came out of review, excluding opt-outs.

[Try a partial reply](docs/extraction.md#field-level-evidence-recovery) · [Check the method and scores](evals/README.md#phase-22-field-level-evidence-recovery)

### Can a buyer clear a review after changing the subject?

**Phase 21 remains experimental.** Gemini's daily quota allowed a paired comparison on 32 of 60 fresh scripts. Phase 21 matched Phase 20 on final actions. All 14 conversations that entered review before the last turn stayed there, excluding opt-outs. The new checks also retained fewer correct financial fields, down from 154 to 145 out of 166.

| Policy | Correct final action | Reviews | Required reviews retained | Model calls before retries |
| --- | ---: | ---: | ---: | ---: |
| Rules | 7/32 | 24 | 3/5 | 0 |
| Gemini with strict validation | 8/32 | 29 | 5/5 | 63 |
| Phase 17 | 10/32 | 27 | 5/5 | 62 |
| Phase 20 | 12/32 | 25 | 5/5 | 44 |
| Phase 21 | 12/32 | 25 | 5/5 | 44 |

In `stateful-001`, the buyer came back with both a down payment and a quarterly limit. The worker could not verify the entire reply, so it held the conversation and left those amounts out of the profile. Phase 21 identified three of seven viewing-ready buyers with no false positives. The sample is small and depends on capture order.

[Read the partial benchmark](reports/stateful.md) · [Inspect the scripts](evals/stateful/cases.jsonl) · [Try an interrupted conversation](docs/extraction.md#conversation-state-and-review-recovery)

### Can one question save a consultant handoff?

On 60 new synthetic conversations, Phase 20 sent 40 buyers to review. That saved 9 handoffs compared with rules and 11 compared with strict Gemini. **Phase 17 still made the most correct decisions.** Phase 20 matched Phase 19 with 47 fewer model calls before retries.

| Policy | Correct final action | Reviews | Required reviews retained | Model calls |
| --- | ---: | ---: | ---: | ---: |
| Rules | 13/60 | 49 | 6/9 | 0 |
| Gemini with strict validation | 14/60 | 51 | 7/9 | 99 |
| Phase 17 | 31/60 | 38 | 9/9 | 93 |
| Phase 19 | 29/60 | 40 | 9/9 | 123 |
| Phase 20 | 29/60 | 40 | 9/9 | 76 |

The tradeoff shows up in the [buyer scripts](evals/selective/cases.jsonl). In `selective-035`, the buyer needed delivery before 2028. Phase 20 correctly ruled out the inventory where Phase 17 requested review. Three other decisions went the other way. In `selective-001`, a buyer declined a viewing and asked for details. Phase 20 escalated a conversation that Phase 17 correctly kept in follow-up.

Only one of five targeted questions resolved the issue on the next turn. Phase 20 identified four of 15 viewing-ready buyers, with no false positives. One provider failure left total token usage unknown. The comparison uses fixed replies, so it cannot measure whether a question persuades a buyer to respond.

[See all measures](reports/selective.md) · [Verify the benchmark](evals/README.md#phase-20-selective-clarification) · [Try selective clarification](docs/extraction.md#selective-clarification)

### When is a second Gemini call worth it?

**Phase 17 remains the recommended hybrid for this workload.** On 60 fresh synthetic conversations, Phase 19 requested a second interpretation on 33 of 100 eligible buyer turns. It used one of those replies to ask a useful follow-up. Two other conversations that Phase 17 handled correctly went to review. The adaptive policy used 106,237 tokens compared with 75,533 for Phase 17, counting final attempts.

| Fresh benchmark | Rules | Gemini with strict validation | Phase 17 | Phase 18 | Phase 19 |
|---|---:|---:|---:|---:|---:|
| Correct final action | 16/60 | 15/60 | **31/60** | 20/60 | 30/60 |
| Viewing-ready buyers found | 0/15 | 0/15 | 4/15 | 1/15 | 3/15 |
| Final reviews | 39 | 52 | 38 | 49 | 39 |
| False ready | 1 | 0 | 0 | 0 | 0 |

The confidence estimates were useful for predicting whether the first pass captured the buyer’s new information. For example, the partial group had a forecast of 52.8% and an observed success rate of 18/34 (52.9%). That forecast cannot tell us whether another call will help. All five policies caught all six opt-outs.

The [adaptive policy](docs/extraction.md#adaptive-qualification) remains opt-in. See the [paired benchmark](reports/adaptive.md) and [calibration method](evals/README.md#phase-19-adaptive-routing).

### Does asking Gemini to explain uncertainty improve qualification?

**Phase 17 remains the better choice on this benchmark.** Phase 18 asks Gemini to identify confirmed facts, open decisions and links to earlier messages. Python checks each proposal against the buyer’s words before updating the profile. Both policies were evaluated on the same 60 new synthetic conversations.

| Fresh benchmark | Rules | Gemini with strict validation | Phase 17 | Phase 18 |
|---|---:|---:|---:|---:|
| Correct final action | 17/60 | 16/60 | **32/60** | 24/60 |
| Viewing-ready buyers found | 0/15 | 0/15 | **6/15** | 5/15 |
| Final reviews | 42 | 53 | 37 | 45 |
| False ready | 0 | 0 | 0 | 0 |

Phase 18 corrected three Phase 17 mistakes but sent eleven previously correct decisions to review. Six of those buyers needed follow-up, three were ready for a viewing and two had no matching unit. Every policy recognized all six opt-outs.

The [semantic policy](docs/extraction.md#semantic-qualification) is opt-in. The [paired results](reports/semantic.md) and [evaluation method](evals/README.md#phase-18-semantic-qualification) explain the trade-off and how to verify the scores.

### What happens when a buyer comes back with an answer?

A buyer asks for “2 or 3 bedrooms”. Midan asks which size to search for. The reply “3. My budget 10m” answers that question and adds a second constraint. In [Phase 17](docs/extraction.md#model-led-conversation-recovery), Midan uses the delivered question to interpret “3” and checks Gemini’s budget proposal against the rest of the message.

On [60 fresh synthetic conversations](reports/reasoning-initial.md), both hybrids got 24 final actions right. All four pipelines missed two Egyptian Arabic requests to stop contact. After correcting intake and reviewing a subset of failed conversations, I replayed the same model responses.

| Correct final action | Rules | Gemini with strict validation | Phase 16 hybrid | Phase 17 hybrid |
|---|---:|---:|---:|---:|
| Fresh run | 12/60 | 15/60 | 24/60 | 24/60 |
| Release replay | 14/60 | 17/60 | 26/60 | **31/60** |

The [release replay](reports/reasoning.md) caught all six opt-outs. Phase 17 recovered 3 of 20 eligible reviews and identified 5 of 15 viewing-ready buyers, with zero false ready decisions. The seven additional correct actions all came from inspected examples. The policy remains opt-in pending a new evaluation. See the [method and limitations](evals/README.md#phase-17-conversational-reasoning).

### Can a follow-up prevent an unnecessary review?

“Installment 275k” gives Midan an amount without a payment schedule. In [clarification mode](docs/extraction.md#targeted-clarification), it asks how often the buyer can pay. If the buyer replies “quarterly”, Midan saves the two facts together and keeps each quote on its original message.

The [first run](reports/clarification-initial.md) used 60 new synthetic conversations, split evenly between Egyptian Arabic, English and mixed messages. Each pipeline saw the same buyer turns. Gemini used the strict whole-message validator in the standalone comparison.

| First run | Rules | Gemini | Phase 15 hybrid | Phase 16 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 18/60 | 14/60 | 25/60 | **28/60** |
| Viewing-ready buyers found | 0/15 | 0/15 | 2/15 | 3/15 |
| Sent to a consultant | 42 | 53 | 44 | 41 |

Phase 16 resolved 7 of 9 targeted questions on the next turn. It recovered none of the 24 eligible cases it initially held. All four pipelines caught all six opt-outs and made zero false ready decisions.

After inspecting the first 30 scripts, I expanded support for payment replies and deferred decisions. The [release replay](reports/clarification.md) reached 31/60. All three gains came from those first 30 scripts. Recovery remained weak at 1/22, and 11 of 15 viewing-ready buyers were missed. This policy remains opt-in. See the [evaluation method](evals/README.md#phase-16-clarification-and-recovery).

### What happens when Gemini reads the inquiry first?

**Phase 15 correctly routed 44 of 60 fresh conversations.** Phase 14 got 27 right on the same buyer messages. The new hybrid identified 10 of 15 viewing-ready buyers and sent 25 conversations to a consultant. No buyer was incorrectly marked ready in this sample.

| Fresh benchmark | Rules | Gemini with strict validation | Phase 14 hybrid | Phase 15 hybrid |
|---|---:|---:|---:|---:|
| Correct final decisions | 17/60 | 16/60 | 27/60 | **44/60** |
| Ready buyers identified | 1/15 | 1/15 | 4/15 | **10/15** |
| Correct financial fields | 38/256 | 11/256 | 177/256 | **210/256** |
| Final reviews | 46 | 53 | 42 | **25** |
| Turns sent to Gemini | 0 | 102 | 63 | 101 |

Gemini proposes facts and quotes. Python checks each payment against its role, confirms the installment frequency and checks the buyer’s intent. A rejected deposit can leave a verified bedroom count available to the consultant. Midan still handles inventory, routing and bookings in code.

All four pipelines missed one Arabic opt-out. After expanding the intake rule, Phase 15 reached 45/60 on a replay and caught all six opt-outs. On that replay, Gemini proposed 361 of 366 new or changed values correctly. Phase 15 retained 328 correctly, compared with 277 for Phase 14.

The extra model calls helped prevent some reviews. Once a conversation entered review, none of the six eligible cases recovered automatically. Egyptian Arabic also trailed English on the fresh set (11/20 versus 16/20). The AI-first option remains experimental and the local demo still defaults to replay.

[Fresh results](reports/risk-initial.md) · [Replay after fixes](reports/risk.md) · [Field audit](reports/risk-proposals.md) · [Try AI-first qualification](docs/extraction.md#ai-first-qualification)

### Does model-led extraction generalize?

**Phase 14 tied Phase 13 on two fresh sets of 60 synthetic conversations.** Gemini selected buyer quotes and flagged requirements it could not represent. Python checked the amounts, payment frequency and intent against the original clauses. Each set included Egyptian Arabic, English and mixed-language messages.

| Correct final decisions | Rules | Gemini with strict validation | Phase 13 hybrid | Phase 14 hybrid |
|---|---:|---:|---:|---:|
| [First set](reports/generalization.md) | 15/60 | 14/60 | 15/60 | 15/60 |
| [Second set, first run](reports/transfer-initial.md) | 12/60 | 13/60 | 14/60 | 14/60 |
| [Second set, replay after fixes](reports/transfer.md) | 14/60 | 15/60 | 16/60 | 16/60 |

The second run exposed two missed opt-outs. Recognizing both accounts for the entire two-decision gain on replay. The revised hybrid captured more purchase budgets than Phase 13 (29/79 versus 24/79) and more viewing intentions (12/39 versus 6/39), but fewer complete installment schedules (13/47 versus 16/47).

**Where do the details go?** On the second set, Gemini [proposed 329 of 338 new or changed values](reports/proposal-audit.md) correctly with a matching quote. Across those same 338 values, Phase 14 recorded 149 correctly in the buyer profile, Phase 13 recorded 156, rules recorded 65 and strict Gemini recorded 16. Checking a quote against a full sentence still loses useful details. Accepting every proposal would also have recorded three wrong values.

Only one of 15 ready buyers reached the viewing stage. All 80 model-assisted turns on the revised replay required review. No buyer was incorrectly marked ready. The demo defaults to replay while hybrid qualification remains experimental. See the [evaluation method](evals/README.md#phase-14-generalization-and-transfer).

### When can a buyer clear a review?

A buyer who first gives a deposit percentage can later state a limit in Egyptian pounds. Midan keeps the other verified details and checks whether that amount resolves the outstanding question. A different bedroom count or a new installment schedule still needs evidence. [Try a two-message recovery](docs/extraction.md#recovering-a-buyer-brief).

**Phase 13 remains experimental.** The first run on 60 new synthetic inquiries got 15 decisions right. We inspected the first 30 scripts to improve the parser, then scored all four pipelines again. The gains came entirely from those first 30. On the other 30, the new hybrid tied the previous hybrid and missed all nine viewing-ready buyers.

| Pipeline | Correct on first 30 | Correct on remaining 30 | Ready buyers found overall | Final reviews |
| --- | ---: | ---: | ---: | ---: |
| Rules | 8/30 | 7/30 | 0/15 | 47 |
| Gemini with strict validation | 8/30 | 8/30 | 0/15 | 53 |
| Phase 12 hybrid | 8/30 | 8/30 | 0/15 | 53 |
| Phase 13 hybrid | 22/30 | 8/30 | 5/15 | 39 |

The new hybrid recovered one of 23 eligible initial reviews. It correctly resolved 10 of the 33 cases that Phase 12 initially flagged, mostly by avoiding review. Exact payment and frequency matches fell from 52/60 to 48/60. No pipeline marked an unqualified buyer ready.

The comparison shares grouped Gemini responses across workflows. Seven groups used Gemini 3.7 Flash and one used Gemini 3 Flash Preview after a quota limit. All six opt-outs were caught after updating the shared detector. [Initial results](reports/qualification-initial.md) · [Revised results](reports/qualification.md) · [Method and limitations](evals/README.md#qualification-and-review-recovery)

### Can Midan understand a short reply?

In hybrid mode, Midan can interpret “yes” after a viewing question or “10m” after a budget question. It checks which question actually reached the buyer. If the answer is ambiguous, it can ask once for clarification before handing the conversation to a consultant. [Try the guided conversation](docs/extraction.md#try-a-guided-conversation).

**Interim comparison.** Gemini's daily quota left 12 of 120 synthetic conversations unfinished. The table covers the same 108 complete conversations for every pipeline, with 36 each in Egyptian Arabic, English and mixed language. All model paths shared Gemini 3.5 Flash Lite responses.

| Pipeline | Correct final action | Viewing-ready buyers found | Useful questions |
| --- | ---: | ---: | ---: |
| Rules | 33/108 | 0/27 | 7/51 |
| Gemini with strict validation | 30/108 | 0/27 | 3/23 |
| Phase 11 hybrid | 32/108 | 1/27 | 9/34 |
| Dialogue hybrid | 34/108 | 2/27 | 20/42 |

The dialogue hybrid correctly interpreted nine short answers using the previous question. It still sent 89 conversations to review. No pipeline incorrectly marked a buyer ready. Fixed scripts can favor the expected question order, and a one-case lead over rules is too small to establish an advantage. Replay remains the default.

The first run missed three opt-outs in the paired set. After expanding the shared detector, all four pipelines caught 14/14. These are post-fix scores. [Read the benchmark](reports/dialogue.md) or [reproduce it](evals/README.md#dialogue-benchmark).

### What changes when Midan keeps verified details?

A buyer gives a budget of EGP 10 million, then writes “Budget 11m. 2 beds”. Hybrid keeps the original budget and records the two-bedroom requirement. The consultant can confirm the new budget without entering the bedroom count again. [How review recovery works](docs/extraction.md#hybrid-qualification)

The [independent recovery test](https://github.com/Zeyad-101/new-cairo-viewing-desk/blob/7587c49116e81a0b1dcf06463b41c751dbe118b7/reports/recovery.md) covered 120 new conversations and 220 turns. The previous and revised hybrids used the same Gemini 3.5 Flash-Lite replies. Field-level checks raised exact payment matches from 5 to 50 out of 84. Correct final actions fell from 33 to 31 out of 120. No eligible conversation recovered from initial review.

We then revised how Midan handles clarifications, colloquial phrases and opt-outs. The [follow-up replay](reports/recovery.md) uses those same cases, so the scores below measure performance on known examples.

| Pipeline | Correct final action | Exact installment and frequency | Model requests | Final reviews |
|---|---:|---:|---:|---:|
| Rules | 45/120 | 17/84 | 0 | 86 |
| Gemini | 35/120 | 4/84 | 205 | 103 |
| Hybrid | 37/120 | 54/84 | 162 | 101 |

Hybrid recovered 2 of 45 eligible conversations. All 15 opt-outs were detected after the fix. **Keep hybrid experimental.** All three pipelines missed all 30 viewing-ready buyers. Better payment extraction has yet to produce reliable qualification. [Run the comparison](evals/README.md#review-recovery)

### Earlier language challenge

We tested [120 new synthetic conversations](reports/challenge.md) in Egyptian Arabic, English and a mix of both. Each pipeline used the same inventory. Gemini and hybrid shared the same model responses where both needed one.

| Pipeline | Correct final action | Model requests | Sent to review |
|---|---:|---:|---:|
| Rules | 25/120 | 0 | 105 |
| Gemini 3.1 Flash-Lite | 24/120 | 197 | 114 |
| Hybrid | 22/120 | 139 | 116 |

Hybrid cut requests by 29% but missed all 30 buyers eligible for a viewing, as did both alternatives. Gemini proposed the correct installment and frequency on 69 of 72 turns containing both pieces of evidence. The earlier validator rejected entire turns over a single unsupported detail, which motivated the field-level checks above.

Three provider requests failed, including one daily quota rejection. The comparison includes these failures. The original opt-out detector caught 4 of 15 requests. After we expanded it, all 15 passed on replay. The [report](reports/challenge.md#opt-out-audit) separates this fix from the first comparison.

### Does the original workflow still work?

| Rules baseline on the frozen synthetic set | Result |
|---|---:|
| Correct final action | 119 / 120 |
| Exact installment amount and frequency when both were known | 106 / 106 |
| Conversations per language group | 40 |
| Total buyer turns | 213 |

The [one missed action](evals/README.md) involved quarterly payments without an amount. These examples use a controlled vocabulary. The [regression report](reports/evaluation.md) includes field errors, timing boundaries, confusion tables and predictions.

```powershell
uv run --frozen playwright install chromium
uv run --frozen --env-file .env pytest -q --ignore=tests/test_flows.py -k "not live_smoke"
uv run --frozen python -m evals.run --mode baseline
```

The baseline command rewrites the report and run metadata, including timings. [Run the separate Docker suite](docs/local-intake.md#verify-the-installation) to exercise real webhooks, outages and restarts. See [the walkthrough](docs/demo.md) for resetting the examples.

## English walkthrough

| Time | What happens |
|---|---|
| 0:00 | The consultant checks the queue for inquiries that need a reply. |
| 0:15 | A buyer asks in Arabic for a two-bedroom apartment in the Fifth Settlement and a Saturday viewing. |
| 0:35 | The desk asks about installments. The buyer sets a quarterly cap of EGP 280,000. |
| 0:55 | The consultant checks the original words and compares the two schedules. Only A fits the quarterly cap. |
| 1:15 | The consultant approves viewing times for the model apartment. The times remain available until selection. |
| 1:35 | The buyer picks 11 a.m. Playwright drops the first response. Retrying returns the same booking ID. |
| 1:50 | The consultant checks the event history and sees one confirmed appointment. |
