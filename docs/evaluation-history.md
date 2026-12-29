# Qualification experiments

These notes follow the project from the latest field checks back to the original rules baseline. The scripts and model versions changed between experiments. Compare policies within each table. The [evaluation guide](../evals/README.md) describes how the labels and metrics work.

[Back to Midan](../README.md) · [Latest comparison](../reports/acceptance.md)

## What carried over to the new conversations?

On [100 new conversations](../reports/acceptance.md), the archived and release hybrids agreed on every final action. Both found 26/34 qualified buyers with zero false approvals. Of 24 conversations in review before the final message, three exited correctly and 21 stayed in review. Cases 079 and 093 qualified. Case 014 had no matching apartment. The [turn history](../reports/acceptance_turns.csv) separates these outcomes from questions asked before a review.

The capture resumed after a daily quota pause and covered all 160 eligible histories. The first run exposed two handover issues in profiles still under review. Case 019 corrected an earlier date to “before 2030”. The verifier now derives the end of 2029 directly from that wording and keeps the uncertain response in review. Case 022 described a possible deadline using “جايز” (maybe). The verifier now leaves that field open. The [tests](../tests/test_final_recovery.py) cover both conditions.

Replaying the same responses after these fixes left all 100 final decisions unchanged. The corrected profiles matched 977 of 1,078 known field values across 166 messages. The other 101 were missing. These field counts include the fixes informed by the sample.

## Can two later answers resolve one earlier review?

In case 040, the buyer said they were still working out both the deposit and the installment. The desk kept the inquiry in review after the deposit arrived. It could qualify the buyer only after the next message supplied both a payment limit and frequency. The [review logic](../src/desk/ledger.py) checks the outstanding requirements against the later messages. The [regression tests](../tests/test_final_recovery.py) include extra conditions that still require a consultant.

On the [100 development conversations](../reports/recall_acceptance_replay.md), the release recovered 14 of 18 missed qualified buyers. All 16 previously qualified buyers stayed ready. Of the other six decisions that changed, three buyers wanted to wait, two had no match, and one needed a question. Correct final decisions went from 72 to 92. Reviews fell from 52 to 32, including all 24 mandatory reviews. Three conversations left an earlier review correctly. Most of the improvement came from interpreting the initial messages before review was necessary.

Cases 018, 063, 085 and 087 still required manual review despite their qualified labels. These four misses are part of the published development result. The [new scripts](../evals/acceptance/cases.jsonl) were authored separately. Their [paired results](../reports/acceptance_actions.csv) are the comparison to use when assessing generalization.

## How many of the 19 missed buyers came back?

On the [development replay](../reports/followup_recall_replay.md), 12 of those buyers moved from review to ready. The previous 15 stayed ready. Correct decisions went from 71 to 88 and reviews fell from 53 to 36. Two conversations that were already in review reached a correct automatic decision. Most of the improvement came from interpreting the buyer’s words before a review was necessary.

The [new scripts](../evals/recall/cases.jsonl) used different wording with the same class counts and inventory. The [first run](../reports/recall_first_actions.csv) found 15 buyers against the previous release’s 13 and improved five final decisions. Cases 007 and 015 illustrate why a purchase ceiling and a bedroom count both matter. No previously correct final decision regressed.

Three explicit corrections still left an old value in the profile. In cases 031 and 039 Gemini marked both the amount and the frequency as corrected. The verifier now treats the pair as one payment requirement. One buyer raised their limit and qualified. The other lowered it and had no match. In case 060 the model expanded للمقدم to المقدم in its quote. Python could independently verify the complete deposit clause and store the buyer’s exact wording. The earlier hold stayed in place.

The [corrected replay](../reports/recall_actions.csv) found 16/34 qualified buyers with no false approvals. It improved seven decisions against the previous release, including three more qualified buyers. The [turn history](../reports/recall_turns.csv) shows only one correct exit from an earlier review in each release, case 042. The new policy kept 30 conversations on hold after an earlier review, down from 33. No incorrect exits occurred. Of 1,101 known field values across all turns, 975 were captured correctly and 126 were missing. The updated policy needs a separate sample to establish how often these correction patterns recur.

## When does a follow-up save a consultant’s time?

On the [previous development set](../reports/intent_followup_replay.md), verified payment and housing details raised qualified buyer recall from 14/34 to 24/34. Correct decisions rose from 57 to 72. Reviews fell from 67 to 52. All eight conversations that reached review before the final message stayed there. No targeted clarifications fired.

The [new sample](../evals/followup/cases.jsonl) had 159 messages from 100 synthetic buyers. The [first run](../reports/followup_first_actions.csv) improved one final decision over the previous release, from 68 to 69 correct. Both found 13 of 34 qualified buyers with zero false approvals. Case 096 supplied a monthly payment limit after a question, ruling out the available plans.

Field checks found four stale values after explicit corrections. The verifier now checks the replacement against the entire first clause, then checks any viewing request separately. The [same-sample replay](../reports/followup_actions.csv) accepted a revised deposit in case 078 and a revised handover deadline in 093. Both qualified. Cases 056 and 077 retained their earlier holds with updated values. The resulting 71 correct decisions and 15 qualified buyers include a fix informed by these cases. A new sample is needed to measure how well it generalizes.

The [turn history](../reports/followup_turns.csv) shows seven targeted questions. Two conversations ended ready for a viewing, two had no matching plan and three stayed in review. The previous release exited four of 42 earlier reviews correctly. The new version asked questions in three of those cases before review was necessary. It recovered one of 35 earlier reviews, case 068, when a down payment limit of EGP 979,999 ruled out a match. Neither version made an incorrect review exit.

## Can a model identify the role of a payment safely?

Gemini proposes what each buyer statement means. The [verifier](../src/desk/proposal.py) checks that the proposed role explains the words around the exact quote. Python independently recalculates monetary values and compares the schedule with inventory. A buyer saying they owe a payment has described a debt. A request to read a purchase document does not authorize an in-person visit. Both cases surfaced during adversarial review and are covered by [regression tests](../tests/test_ai_verify.py).

The [development replay](../reports/meaning_intent_replay.md) on the previous 100 conversations used the original Gemini 3.1 Flash-Lite replies. Qualified buyers found rose from 5/34 to 18/34, and correct decisions rose from 42 to 65. That sample guided development.

The [fresh comparison](../reports/intent.md) used Gemini 3.5 Flash-Lite for all 128 eligible histories after the 3.1 quota ran out. The earlier partial capture was excluded. Different model versions and wording make cross-dataset comparisons unreliable. On the same fresh messages, the AI-led hybrid improved on [the archived release](../reports/intent_actions.csv) in seven cases without losing a correct decision. Three additional buyers qualified, three inquiries had no match and one needed a question.

The three additional approvals depended on different evidence. In `intent-034`, the buyer had EGP 1.1 million available up front. In `intent-065`, the third message asked to come see the apartment. In `intent-087`, the first turn specified a quarterly ceiling. In contrast, `intent-059` explicitly asked for a WhatsApp video viewing only. Phase 21 incorrectly marked this buyer ready. The previous and AI-led hybrids both held the request.

The AI-led hybrid found 14/34 qualified buyers and made no false approvals in 66 other cases. It recorded 709 of 883 known field observations correctly, with no wrong or unsupported values. Phase 21 recorded 710 correctly and one unsupported value. All 11 non-opt-out conversations already in review before the last turn stayed there. The gain came from avoiding review earlier in the conversation.

## Can the validator recognize the same request in different words?

The [development replay](../reports/payment_meaning_replay.md) improved from 4/20 to 16/20 qualified buyers. The validator checks a proposed fact against its role in the surrounding clause. It can recognize a viewing request with a companion, check a location and bedroom count in either order, and accept a later installment answer when that was the only open question.

The [fresh test](../reports/meaning.md) contained 100 independently authored synthetic conversations. The [paired decisions](../reports/meaning_actions.csv) show three changes from the previous release. The revised hybrid ruled out a listing in `meaning-025`, asked for more information in `meaning-057` and recognized a qualified buyer in `meaning-092`. Those three cases avoided unnecessary review. No conversation already held for review returned to automated qualification in this sample. All 23 non-opt-out cases that entered review before the final message remained there.

Phase 21 and the revised hybrid each identified five of the 34 qualified buyers. They agreed on three of those five. Phase 21 also marked a Zoom-only request ready for an in-person viewing in `meaning-098`. The revised hybrid kept all 24 mandatory reviews, with no false approvals among the 66 other buyers. The small number of approvals limits what this says about future error rates.

Two corrections affected evaluation. During label review, the intake filter missed “مش عايز أي رسائل تاني”. The first capture included 133 synthetic histories. All policies used the same corrected intake, which excluded that one response and left 132 eligible histories. All six opt-outs count in the final results.

After the first scoring pass, a field audit found that the validator had stored EGP 320,000 quarterly for `meaning-030`. The buyer was still deciding between two amounts. Keeping the range together removed both unsupported fields. The conversation stayed in review, all 100 final decisions remained identical and the count of correct field observations stayed at 682/927. The published report uses the corrected replay. These examples are now development data.

## Where did the payment fix help?

In the [original Egyptian Arabic test](../reports/egyptian.md), two qualified buyers stayed in review. In `egyptian-001`, the buyer opened with “مسا الخير” and later confirmed a quarterly payment with “أقدر عليهم”. In `egyptian-006`, “الحد ٩ مليون و٨٠٠ ألف للشقة كلها” set the budget for the entire apartment. Gemini had supplied the right numbers. The validator now recognizes the greeting, the first-person statement of affordability and the whole-apartment price limit. A [boundary test](../tests/test_payment_recovery.py) rejects the match when either limit falls one pound short.

Replaying the [same 50 model responses](../reports/egyptian_payment_replay.md) changed only those two final decisions. Correct actions rose from 23 to 25 out of 30, and correct field observations rose from 300 to 304 out of 329. All ten qualified buyers were identified. No other buyer was marked ready.

The [fresh test](../reports/payment.md) doubled the sample to 60 and used different wording. Neither release had an advantage. Both identified four of 20 ready buyers and made [the same 60 decisions](../reports/payment_actions.csv). Both kept all 14 mandatory reviews and four opt-outs. Neither promoted any of the 40 other buyers. The two earlier experimental policies each caught ten qualified buyers with zero false positives on this sample.

Of the 16 qualified buyers held for review, eight lacked a validated installment amount and frequency, seven lacked a price ceiling and seven lacked viewing intent. These groups overlap. Two buyers had complete profiles and still went to review. For example, `payment-036` asked to visit with a parent. The next question is when a complete profile supplies enough evidence to close an earlier review. The [per-turn predictions](../reports/payment.json) preserve those cases for debugging.

## How often does Midan recognize a viewing request in Egyptian Arabic?

The [previous multilingual check](../reports/transfer_check.md) exposed three missed buyers in Arabic. A connected deposit, a colloquial booking request and an exclusive deadline each caused an unnecessary review. On the [same responses](../reports/transfer_check_arabic_replay.md), the revised policy recognized all four ready Arabic buyers, up from one. Across languages it found 11 of 12 and made 34 of 36 decisions correctly. The stricter check routed a request for a viewing tomorrow to review even though the payment frequency already ruled out a match. Correct field observations fell from 373 to 365 out of 387. The extra guard for unsupported conditions withheld one previously recognized installment schedule when the buyer required a fully finished apartment.

The [new Egyptian Arabic set](../reports/egyptian.md) was held back until the first scoring pass. A separate safety review then found that remote tours could pass as requests for in-person visits. After tightening the check, I replayed the same responses. All 30 final decisions stayed the same. One Friday viewing preference lost its intent field in a case already under review, reducing the number of correct field observations from 301 to 300 out of 329. The [previous release](../reports/egyptian_actions.csv) found 7 of 10 ready buyers, and the new one found 8. The remaining two went to review. Both versions kept all eight mandatory reviews and all three opt-outs. No false-ready decisions occurred among the 20 other inquiries.

## Did mixed-language payment checks help on new inquiries?

The [previous release](../reports/confirmation.md) found three of nine eligible buyers on 24 conversations. Checking the payment frequency before separating connected amounts and recognizing a direct viewing request raised that to [seven on replay](../reports/confirmation_development.md). Those examples informed the changes.

On the [next 36 conversations](../reports/transfer_check.md), the previous release found six of twelve eligible buyers and the next version found seven. The [paired decisions](../reports/transfer_check_actions.csv) differed on one inquiry. All five remaining misses went to review, including three of the four eligible buyers writing in Egyptian Arabic.

## What happened to the 15 missed buyers?

All 15 ended in review. Three already had eight correct fields. Midan could not connect a later answer to an earlier open question. The other 12 lost at least one fact during validation, often a deposit or viewing request.

The revised workflow recognized [11 of 15 on replay](../reports/fieldwise_holdout_replay.md). On a separate set of 36 conversations the [first revision](../reports/readiness.md) identified 2 of 12. After work on payment wording and joint requests, the [same cases](../reports/readiness_replay.md) yielded 7 of 12. Both sets informed development. The [independent comparison](../reports/confirmation.md) uses a third set.

## Which details can a consultant keep when a buyer's reply is unclear?

A buyer answers a budget question with “10m. 1m down. Must include parking.” Phase 22 records the two amounts with their source quotes and leaves parking for the consultant. The payment evidence survives even though the conversation stays in review.

**Phase 22 remains opt-in.** On the [independent holdout](../reports/fieldwise_holdout.md), it got 46 of 51 installment amounts and frequencies right, up from 35 for Phase 21. It also sent three more buyers to review and missed every viewing-ready buyer. Phase 20 retained the most correct fields and tied Phase 21 for the best final decisions in this comparison.

| Policy | Correct fields across turns | Correct final actions | Reviews | Ready buyers identified |
| --- | ---: | ---: | ---: | ---: |
| Rules | 190/548 | 16/60 | 36 | 0/15 |
| Gemini with strict validation | 70/548 | 16/60 | 51 | 0/15 |
| Phase 20 | 486/548 | 23/60 | 46 | 1/15 |
| Phase 21 | 428/548 | 23/60 | 46 | 1/15 |
| Phase 22 | 440/548 | 20/60 | 49 | 0/15 |

The [first run](../reports/fieldwise.md) exposed a problem with checking the same information twice. A second parser discarded district and bedroom evidence that had passed the housing checks. We revised that path and evaluated it on 60 different synthetic conversations. Phase 22 gained 62 correct field observations and lost 50 against Phase 21 on those new scripts. None of the 25 conversations that went into review before the final turn came out of review, excluding opt-outs.

[Try a partial reply](../docs/extraction.md#field-level-evidence-recovery) · [Check the method and scores](../evals/README.md#phase-22-field-level-evidence-recovery)

## Can a buyer clear a review after changing the subject?

**Phase 21 remains experimental.** Gemini's daily quota allowed a paired comparison on 32 of 60 fresh scripts. Phase 21 matched Phase 20 on final actions. All 14 conversations that entered review before the last turn stayed there, excluding opt-outs. The new checks also retained fewer correct financial fields, down from 154 to 145 out of 166.

| Policy | Correct final action | Reviews | Required reviews retained | Model calls before retries |
| --- | ---: | ---: | ---: | ---: |
| Rules | 7/32 | 24 | 3/5 | 0 |
| Gemini with strict validation | 8/32 | 29 | 5/5 | 63 |
| Phase 17 | 10/32 | 27 | 5/5 | 62 |
| Phase 20 | 12/32 | 25 | 5/5 | 44 |
| Phase 21 | 12/32 | 25 | 5/5 | 44 |

In `stateful-001`, the buyer came back with both a down payment and a quarterly limit. The worker could not verify the entire reply, so it held the conversation and left those amounts out of the profile. Phase 21 identified three of seven viewing-ready buyers with no false positives. The sample is small and depends on capture order.

[Read the partial benchmark](../reports/stateful.md) · [Inspect the scripts](../evals/stateful/cases.jsonl) · [Try an interrupted conversation](../docs/extraction.md#conversation-state-and-review-recovery)

## Can one question save a consultant handoff?

On 60 new synthetic conversations, Phase 20 sent 40 buyers to review. That saved 9 handoffs compared with rules and 11 compared with strict Gemini. **Phase 17 still made the most correct decisions.** Phase 20 matched Phase 19 with 47 fewer model calls before retries.

| Policy | Correct final action | Reviews | Required reviews retained | Model calls |
| --- | ---: | ---: | ---: | ---: |
| Rules | 13/60 | 49 | 6/9 | 0 |
| Gemini with strict validation | 14/60 | 51 | 7/9 | 99 |
| Phase 17 | 31/60 | 38 | 9/9 | 93 |
| Phase 19 | 29/60 | 40 | 9/9 | 123 |
| Phase 20 | 29/60 | 40 | 9/9 | 76 |

The tradeoff shows up in the [buyer scripts](../evals/selective/cases.jsonl). In `selective-035`, the buyer needed delivery before 2028. Phase 20 correctly ruled out the inventory where Phase 17 requested review. Three other decisions went the other way. In `selective-001`, a buyer declined a viewing and asked for details. Phase 20 escalated a conversation that Phase 17 correctly kept in follow-up.

Only one of five targeted questions resolved the issue on the next turn. Phase 20 identified four of 15 viewing-ready buyers, with no false positives. One provider failure left total token usage unknown. The comparison uses fixed replies, so it cannot measure whether a question persuades a buyer to respond.

[See all measures](../reports/selective.md) · [Verify the benchmark](../evals/README.md#phase-20-selective-clarification) · [Try selective clarification](../docs/extraction.md#selective-clarification)

## When is a second Gemini call worth it?

**Phase 17 remains the recommended hybrid for this workload.** On 60 fresh synthetic conversations, Phase 19 requested a second interpretation on 33 of 100 eligible buyer turns. It used one of those replies to ask a useful follow-up. Two other conversations that Phase 17 handled correctly went to review. The adaptive policy used 106,237 tokens compared with 75,533 for Phase 17, counting final attempts.

| Fresh benchmark | Rules | Gemini with strict validation | Phase 17 | Phase 18 | Phase 19 |
|---|---:|---:|---:|---:|---:|
| Correct final action | 16/60 | 15/60 | **31/60** | 20/60 | 30/60 |
| Viewing-ready buyers found | 0/15 | 0/15 | 4/15 | 1/15 | 3/15 |
| Final reviews | 39 | 52 | 38 | 49 | 39 |
| False ready | 1 | 0 | 0 | 0 | 0 |

The confidence estimates were useful for predicting whether the first pass captured the buyer’s new information. For example, the partial group had a forecast of 52.8% and an observed success rate of 18/34 (52.9%). That forecast cannot tell us whether another call will help. All five policies caught all six opt-outs.

The [adaptive policy](../docs/extraction.md#adaptive-qualification) remains opt-in. See the [paired benchmark](../reports/adaptive.md) and [calibration method](../evals/README.md#phase-19-adaptive-routing).

## Does asking Gemini to explain uncertainty improve qualification?

**Phase 17 remains the better choice on this benchmark.** Phase 18 asks Gemini to identify confirmed facts, open decisions and links to earlier messages. Python checks each proposal against the buyer’s words before updating the profile. Both policies were evaluated on the same 60 new synthetic conversations.

| Fresh benchmark | Rules | Gemini with strict validation | Phase 17 | Phase 18 |
|---|---:|---:|---:|---:|
| Correct final action | 17/60 | 16/60 | **32/60** | 24/60 |
| Viewing-ready buyers found | 0/15 | 0/15 | **6/15** | 5/15 |
| Final reviews | 42 | 53 | 37 | 45 |
| False ready | 0 | 0 | 0 | 0 |

Phase 18 corrected three Phase 17 mistakes but sent eleven previously correct decisions to review. Six of those buyers needed follow-up, three were ready for a viewing and two had no matching unit. Every policy recognized all six opt-outs.

The [semantic policy](../docs/extraction.md#semantic-qualification) is opt-in. The [paired results](../reports/semantic.md) and [evaluation method](../evals/README.md#phase-18-semantic-qualification) explain the trade-off and how to verify the scores.

## What happens when a buyer comes back with an answer?

A buyer asks for “2 or 3 bedrooms”. Midan asks which size to search for. The reply “3. My budget 10m” answers that question and adds a second constraint. In [Phase 17](../docs/extraction.md#model-led-conversation-recovery), Midan uses the delivered question to interpret “3” and checks Gemini’s budget proposal against the rest of the message.

On [60 fresh synthetic conversations](../reports/reasoning-initial.md), both hybrids got 24 final actions right. All four pipelines missed two Egyptian Arabic requests to stop contact. After correcting intake and reviewing a subset of failed conversations, I replayed the same model responses.

| Correct final action | Rules | Gemini with strict validation | Phase 16 hybrid | Phase 17 hybrid |
|---|---:|---:|---:|---:|
| Fresh run | 12/60 | 15/60 | 24/60 | 24/60 |
| Release replay | 14/60 | 17/60 | 26/60 | **31/60** |

The [release replay](../reports/reasoning.md) caught all six opt-outs. Phase 17 recovered 3 of 20 eligible reviews and identified 5 of 15 viewing-ready buyers, with zero false ready decisions. The seven additional correct actions all came from inspected examples. The policy remains opt-in pending a new evaluation. See the [method and limitations](../evals/README.md#phase-17-conversational-reasoning).

## Can a follow-up prevent an unnecessary review?

“Installment 275k” gives Midan an amount without a payment schedule. In [clarification mode](../docs/extraction.md#targeted-clarification), it asks how often the buyer can pay. If the buyer replies “quarterly”, Midan saves the two facts together and keeps each quote on its original message.

The [first run](../reports/clarification-initial.md) used 60 new synthetic conversations, split evenly between Egyptian Arabic, English and mixed messages. Each pipeline saw the same buyer turns. Gemini used the strict whole-message validator in the standalone comparison.

| First run | Rules | Gemini | Phase 15 hybrid | Phase 16 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 18/60 | 14/60 | 25/60 | **28/60** |
| Viewing-ready buyers found | 0/15 | 0/15 | 2/15 | 3/15 |
| Sent to a consultant | 42 | 53 | 44 | 41 |

Phase 16 resolved 7 of 9 targeted questions on the next turn. It recovered none of the 24 eligible cases it initially held. All four pipelines caught all six opt-outs and made zero false ready decisions.

After inspecting the first 30 scripts, I expanded support for payment replies and deferred decisions. The [release replay](../reports/clarification.md) reached 31/60. All three gains came from those first 30 scripts. Recovery remained weak at 1/22, and 11 of 15 viewing-ready buyers were missed. This policy remains opt-in. See the [evaluation method](../evals/README.md#phase-16-clarification-and-recovery).

## What happens when Gemini reads the inquiry first?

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

[Fresh results](../reports/risk-initial.md) · [Replay after fixes](../reports/risk.md) · [Field audit](../reports/risk-proposals.md) · [Try AI-first qualification](../docs/extraction.md#ai-first-qualification)

## Does model-led extraction generalize?

**Phase 14 tied Phase 13 on two fresh sets of 60 synthetic conversations.** Gemini selected buyer quotes and flagged requirements it could not represent. Python checked the amounts, payment frequency and intent against the original clauses. Each set included Egyptian Arabic, English and mixed-language messages.

| Correct final decisions | Rules | Gemini with strict validation | Phase 13 hybrid | Phase 14 hybrid |
|---|---:|---:|---:|---:|
| [First set](../reports/generalization.md) | 15/60 | 14/60 | 15/60 | 15/60 |
| [Second set, first run](../reports/transfer-initial.md) | 12/60 | 13/60 | 14/60 | 14/60 |
| [Second set, replay after fixes](../reports/transfer.md) | 14/60 | 15/60 | 16/60 | 16/60 |

The second run exposed two missed opt-outs. Recognizing both accounts for the entire two-decision gain on replay. The revised hybrid captured more purchase budgets than Phase 13 (29/79 versus 24/79) and more viewing intentions (12/39 versus 6/39), but fewer complete installment schedules (13/47 versus 16/47).

**Where do the details go?** On the second set, Gemini [proposed 329 of 338 new or changed values](../reports/proposal-audit.md) correctly with a matching quote. Across those same 338 values, Phase 14 recorded 149 correctly in the buyer profile, Phase 13 recorded 156, rules recorded 65 and strict Gemini recorded 16. Checking a quote against a full sentence still loses useful details. Accepting every proposal would also have recorded three wrong values.

Only one of 15 ready buyers reached the viewing stage. All 80 model-assisted turns on the revised replay required review. No buyer was incorrectly marked ready. The demo defaults to replay while hybrid qualification remains experimental. See the [evaluation method](../evals/README.md#phase-14-generalization-and-transfer).

## When can a buyer clear a review?

A buyer who first gives a deposit percentage can later state a limit in Egyptian pounds. Midan keeps the other verified details and checks whether that amount resolves the outstanding question. A different bedroom count or a new installment schedule still needs evidence. [Try a two-message recovery](../docs/extraction.md#recovering-a-buyer-brief).

**Phase 13 remains experimental.** The first run on 60 new synthetic inquiries got 15 decisions right. We inspected the first 30 scripts to improve the parser, then scored all four pipelines again. The gains came entirely from those first 30. On the other 30, the new hybrid tied the previous hybrid and missed all nine viewing-ready buyers.

| Pipeline | Correct on first 30 | Correct on remaining 30 | Ready buyers found overall | Final reviews |
| --- | ---: | ---: | ---: | ---: |
| Rules | 8/30 | 7/30 | 0/15 | 47 |
| Gemini with strict validation | 8/30 | 8/30 | 0/15 | 53 |
| Phase 12 hybrid | 8/30 | 8/30 | 0/15 | 53 |
| Phase 13 hybrid | 22/30 | 8/30 | 5/15 | 39 |

The new hybrid recovered one of 23 eligible initial reviews. It correctly resolved 10 of the 33 cases that Phase 12 initially flagged, mostly by avoiding review. Exact payment and frequency matches fell from 52/60 to 48/60. No pipeline marked an unqualified buyer ready.

The comparison shares grouped Gemini responses across workflows. Seven groups used Gemini 3.7 Flash and one used Gemini 3 Flash Preview after a quota limit. All six opt-outs were caught after updating the shared detector. [Initial results](../reports/qualification-initial.md) · [Revised results](../reports/qualification.md) · [Method and limitations](../evals/README.md#qualification-and-review-recovery)

## Can Midan understand a short reply?

In hybrid mode, Midan can interpret “yes” after a viewing question or “10m” after a budget question. It checks which question actually reached the buyer. If the answer is ambiguous, it can ask once for clarification before handing the conversation to a consultant. [Try the guided conversation](../docs/extraction.md#try-a-guided-conversation).

**Interim comparison.** Gemini's daily quota left 12 of 120 synthetic conversations unfinished. The table covers the same 108 complete conversations for every pipeline, with 36 each in Egyptian Arabic, English and mixed language. All model paths shared Gemini 3.5 Flash Lite responses.

| Pipeline | Correct final action | Viewing-ready buyers found | Useful questions |
| --- | ---: | ---: | ---: |
| Rules | 33/108 | 0/27 | 7/51 |
| Gemini with strict validation | 30/108 | 0/27 | 3/23 |
| Phase 11 hybrid | 32/108 | 1/27 | 9/34 |
| Dialogue hybrid | 34/108 | 2/27 | 20/42 |

The dialogue hybrid correctly interpreted nine short answers using the previous question. It still sent 89 conversations to review. No pipeline incorrectly marked a buyer ready. Fixed scripts can favor the expected question order, and a one-case lead over rules is too small to establish an advantage. Replay remains the default.

The first run missed three opt-outs in the paired set. After expanding the shared detector, all four pipelines caught 14/14. These are post-fix scores. [Read the benchmark](../reports/dialogue.md) or [reproduce it](../evals/README.md#dialogue-benchmark).

## What changes when Midan keeps verified details?

A buyer gives a budget of EGP 10 million, then writes “Budget 11m. 2 beds”. Hybrid keeps the original budget and records the two-bedroom requirement. The consultant can confirm the new budget without entering the bedroom count again. [How review recovery works](../docs/extraction.md#hybrid-qualification)

The [independent recovery test](https://github.com/Zeyad-101/new-cairo-viewing-desk/blob/7587c49116e81a0b1dcf06463b41c751dbe118b7/reports/recovery.md) covered 120 new conversations and 220 turns. The previous and revised hybrids used the same Gemini 3.5 Flash-Lite replies. Field-level checks raised exact payment matches from 5 to 50 out of 84. Correct final actions fell from 33 to 31 out of 120. No eligible conversation recovered from initial review.

We then revised how Midan handles clarifications, colloquial phrases and opt-outs. The [follow-up replay](../reports/recovery.md) uses those same cases, so the scores below measure performance on known examples.

| Pipeline | Correct final action | Exact installment and frequency | Model requests | Final reviews |
|---|---:|---:|---:|---:|
| Rules | 45/120 | 17/84 | 0 | 86 |
| Gemini | 35/120 | 4/84 | 205 | 103 |
| Hybrid | 37/120 | 54/84 | 162 | 101 |

Hybrid recovered 2 of 45 eligible conversations. All 15 opt-outs were detected after the fix. **Keep hybrid experimental.** All three pipelines missed all 30 viewing-ready buyers. Better payment extraction has yet to produce reliable qualification. [Run the comparison](../evals/README.md#review-recovery)

## Earlier language challenge

We tested [120 new synthetic conversations](../reports/challenge.md) in Egyptian Arabic, English and a mix of both. Each pipeline used the same inventory. Gemini and hybrid shared the same model responses where both needed one.

| Pipeline | Correct final action | Model requests | Sent to review |
|---|---:|---:|---:|
| Rules | 25/120 | 0 | 105 |
| Gemini 3.1 Flash-Lite | 24/120 | 197 | 114 |
| Hybrid | 22/120 | 139 | 116 |

Hybrid cut requests by 29% but missed all 30 buyers eligible for a viewing, as did both alternatives. Gemini proposed the correct installment and frequency on 69 of 72 turns containing both pieces of evidence. The earlier validator rejected entire turns over a single unsupported detail, which motivated the field-level checks above.

Three provider requests failed, including one daily quota rejection. The comparison includes these failures. The original opt-out detector caught 4 of 15 requests. After we expanded it, all 15 passed on replay. The [report](../reports/challenge.md#opt-out-audit) separates this fix from the first comparison.

## Does the original workflow still work?

| Rules baseline on the frozen synthetic set | Result |
|---|---:|
| Correct final action | 119 / 120 |
| Exact installment amount and frequency when both were known | 106 / 106 |
| Conversations per language group | 40 |
| Total buyer turns | 213 |

The [one missed action](../evals/README.md) involved quarterly payments without an amount. These examples use a controlled vocabulary. The [regression report](../reports/evaluation.md) includes field errors, timing boundaries, confusion tables and predictions.

```powershell
uv run --frozen playwright install chromium
uv run --frozen --env-file .env pytest -q --ignore=tests/test_flows.py -k "not live_smoke"
uv run --frozen python -m evals.run --mode baseline
```

The baseline command rewrites the report and run metadata, including timings. [Run the separate Docker suite](../docs/local-intake.md#verify-the-installation) to exercise real webhooks, outages and restarts. See [the walkthrough](../docs/demo.md) for resetting the examples.
