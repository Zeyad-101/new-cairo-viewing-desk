# Process a synthetic inquiry

Use the [local API setup](local-intake.md). Run from the source checkout or the Compose image. The example inventory, prompt and replay files live outside the Python package.

## Replay the New Cairo example

The API defaults to `EXTRACT_MODE=replay`. This mode looks up exact buyer turns in [the replay file](../data/replays.json) and makes no model request. Punctuation, spaces and prior turns count. An unknown conversation goes to review.

Use the [local API docs](http://127.0.0.1:18080/docs) and the same `X-Internal-Token` header for both routes. The host port defaults to 18080.

1. Post a new event to `/internal/events` with a fresh conversation ID and the first text below.
2. Post `{"limit": 1}` to `/internal/drain`. This processes the oldest eligible event across the queue. Repeat if older inquiries are waiting. The response counts completed events and the subset sent to review.
3. Send the next text with the same conversation ID and a fresh event ID, then drain again.

| Buyer turn | Expected action |
| --- | --- |
| بدور على شقة غرفتين في التجمع، آخري ١٠ مليون ومعايا مليون مقدم. الاستلام قبل ٢٠٢٩. ينفع أعاين السبت؟ | ask |
| ٢٨٠ ألف كل ٣ شهور بالكتير. | ready |
| actually 250k quarterly | no_match |

To inspect the latest actions locally, run the following from the repository root.

```powershell
docker compose exec -T db psql -U desk -d desk -c "SELECT c.id, c.status, e.sequence, e.state, e.extractor_mode, e.failure_reason FROM conversations c JOIN events e ON c.id=e.conversation_id ORDER BY e.received_at DESC LIMIT 10"
```

The first question and its reminder deadline are stored locally. A stop request immediately blocks later replies. The worker does not book appointments or contact a real buyer.

Include a label or frequency with each amount. For example, “1m down” identifies the deposit and “280k quarterly” identifies a recurring limit. In live mode the provider receives buyer turns only. Hybrid mode can interpret short replies to Midan’s questions.

## Test a model connection

The offline suite runs the live adapter against a local HTTP simulator and mocks provider failures. It does not measure a real model's accuracy.

For a real smoke test, set `EXTRACT_MODE=live`, `MODEL_URL` (the complete HTTPS chat completions endpoint), `MODEL_ID` and `MODEL_API_KEY` privately in `.env`. The live adapter sends synthetic buyer text and prior buyer turns to that endpoint. The provider may charge for requests. Do not put keys in URLs, examples or commits.

```powershell
$env:RUN_LIVE_SMOKE = "1"
try {
    uv run --locked --env-file .env pytest tests/test_extract.py -k live_smoke -q
} finally {
    Remove-Item Env:RUN_LIVE_SMOKE
}
```

This command runs on the host. To change the running API's mode, recreate it with `docker compose up -d --build --wait api`. Switch back to replay before processing the demo queue offline. There is no automatic fallback from live mode to replay.

## Field-level evidence recovery

The current hybrid is opt-in. After the first local setup, edit the existing entries in the ignored `.env` file or add missing ones. Keep one entry per key. Replace the placeholder locally. This sends synthetic conversation history to Gemini and can incur charges.

```dotenv
EXTRACT_MODE=hybrid
HYBRID_POLICY=fieldwise
MODEL_URL=https://generativelanguage.googleapis.com/v1beta/openai/chat/completions
MODEL_ID=gemini-3.5-flash-lite
MODEL_API_KEY=replace-with-your-private-key
```

Run `uv run --frozen python scripts/bootstrap.py` again to apply the settings. The [benchmark commands](../evals/README.md) use a separate ignored `.env.live` file. Changing that file alone leaves the running demo in its existing mode. To return to the offline demo, restore `EXTRACT_MODE=replay`, clear the model key in `.env` and rerun bootstrap.

Try this sequence in a new conversation and drain after each message.

| Buyer message | What to check |
| --- | --- |
| Not sure about my budget | Midan asks for the total price limit. |
| 10m. 1m down. Must include parking. | The budget and deposit belong to the second event. The parking requirement keeps the conversation in review. |

The buyer's first answer can use the last delivered question for context. The deposit needs its own label. The worker checks each proposed value against its source clause before writing the profile. Conflicting prices and conditional amounts can leave a field empty. An installment requires an amount and frequency together. A buyer who withdraws a statement can invalidate the preceding amount.

The worker still has to account for every open decision before resuming qualification. For instance, a request for photos between a deferred budget and a later labeled price cannot settle the budget itself. The [field tests](../tests/test_fieldwise.py) cover both the replay and database paths.

A complete model reply can fail the whole-message check even when each clause has enough evidence. The [second check](../src/desk/ready_evidence.py) verifies quotes, amounts and frequencies against the surrounding clause. It cannot override a model response marked unresolved. A later verified payment schedule can settle “Still figuring out installments.” An unrelated requirement such as “Need a lift” keeps the review open. [Regression tests](../tests/test_ready_evidence.py) cover both outcomes through the worker and evaluator.

In “1.2m deposit و٢٩٥ ألف every three months”, the second amount has its own frequency, so the validator can separate the deposit from the installment. In “١٠ مليون و٥٠٠ ألف” the second number belongs to the same EGP 10.5 million limit. The [mixed-language tests](../tests/test_transfer_check.py) also check that an extra condition, conflicting frequency or unsupported property requirement keeps the buyer out of the ready queue.

### Egyptian Arabic

The [proposal verifier](../src/desk/proposal.py) lets Gemini identify what a phrase means when the existing parser cannot match the full clause. Gemini supplies the field, value, exact quote and an uncertainty flag. Python checks the quote against the original message and accounts for the surrounding words using vocabulary specific to that field. It does not call Gemini a second time. The worker checks the evidence again before saving it.

For example, “شايل مليون وربع للمقدم” assigns EGP 1.25 million to the down payment. The same number described as an existing debt cannot establish affordability. Python recomputes the amount from the quote and requires installment amounts to agree with their quoted frequency. The [inventory matcher](../src/desk/match.py) calculates the actual payment. The [database tests](../tests/test_ai_financial_limits.py) challenge the worker with an inflated total, deposit or installment, swapped roles and a changed frequency.

The additional verification path requires a complete model proposal. A missing quote, a conflicting amount or a condition the verifier cannot account for prevents automatic approval. This can send valid inquiries to review, especially when a buyer combines several payment roles in one phrase.

The field-level policy checks the meaning of each proposed value in its surrounding clause. It can bind a location and bedroom count in either order, keep a companion attached to a viewing request and distinguish a payment frequency from the amount. It checks compound numbers against the original quote before normalizing the surrounding words. A question about a price cannot supply a budget.

For example, “لسه محددتش القسط” leaves the installment open. “كل ٣ شهور أقدر أسدد ٣٢٠ ألف” supplies both the amount and frequency. The worker can now close that review if the remaining evidence agrees. If the earlier message also required a garage, a consultant still has to check that condition. The [worker tests](../tests/test_semantic_recovery.py) exercise both paths and check the saved quotes in PostgreSQL.

“الحد ٩ مليون و٨٠٠ ألف للشقة كلها” sets a total ceiling of EGP 9.8 million. Quoting just “٩ مليون” loses part of that amount. “٢٩٠ ألف كل تلات شهور أقدر عليهم” confirms EGP 290,000 per quarter. The validator checks the complete clause against the proposed amount and frequency together. A conditional promise, a question or a schedule with a missing frequency still needs clarification or review. The [payment tests](../tests/test_payment_recovery.py) also check the case where the buyer falls one pound short.

The [Arabic validator](../src/desk/egyptian.py) compares normalized spelling and digits while retaining the original buyer quote. A deposit and budget may share one sentence. The validator can split “ميزانيتي ١٠ مليون والمتاح مقدم مليون وربع” into a total ceiling of EGP 10 million and a deposit of EGP 1.25 million.

“نستلم قبل ٢٠٣٠” sets the latest handover to December 31, 2029. If a complete model response interprets that as December 31, 2030, the worker can correct the boundary only when the original quote includes the exclusive wording and year in one unambiguous clause. Other conflicting dates need review. A remote viewing request or a pending bank decision cannot authorize an in-person viewing. The [worker tests](../tests/test_dialect.py) cover these cases.

## Clarification across messages

“أقصى قسط ٢٧٥٦٢٥” gives a ceiling and leaves the frequency open. When the rest of the message checks out, Midan asks “القسط اللي قيمته ٢٧٥٬٦٢٥ جنيه ده شهري ولا كل ٣ شهور؟” The amount stays out of the confirmed profile until the buyer answers. The worker saves the amount against the original message and the frequency against the reply.

If the buyer offers two possible amounts, the [question](../src/desk/prompts.py) includes both. A reply of “ربع سنوي” establishes a frequency but leaves the amount undecided. Midan needs a clear selection with a frequency. It cannot silently choose the larger amount to make the listing fit.

For an existing review, the worker checks the earlier messages again. In the [database tests](../tests/test_followup_delivery.py), a buyer defers the deposit and installment, then supplies them in two separate messages. The first answer leaves the profile on hold. The second can release it if both answers check out. A garage requirement or pending bank approval keeps the case with a consultant.

The [follow-up verifier](../src/desk/followup.py) checks Gemini’s proposals against the original wording. The replay and database worker both verify the question before applying the reply. The tests also cover duplicate inquiries, opt-outs, conflicting amounts and a payment one pound below the listing requirement.

An explicit Arabic correction can replace one financial limit or handover deadline. The [field verifier](../src/desk/fieldwise.py) requires a complete proposal and rechecks the entire replacement clause. A revised installment must include its frequency. A separate viewing request needs its own evidence. An earlier unresolved condition still blocks automatic qualification.

### A short reply can supply a complete requirement

If a buyer says “لسه ما قررتش القسط” (I haven’t decided on the installment yet), the desk asks for an amount and a payment frequency. A reply like “آخري ٢٧٥٦٢٥ كل تلات شهور” supplies both. The [Arabic parser](../src/desk/egyptian.py) checks the entire reply before accepting it locally. A targeted answer must also match the open question. The [worker](../src/desk/recovery.py) repeats the check when it writes the buyer’s evidence.

The [database tests](../tests/test_recall_delivery.py) use an apartment requiring EGP 275,625 per quarter. A ceiling one pound lower rules it out. A condition about loan approval keeps the conversation with a consultant. A price quoted for the apartment alone does not establish a buyer’s spending limit.

## Conversation state and review recovery

Phase 21 is opt-in. Set `EXTRACT_MODE=hybrid` and `HYBRID_POLICY=stateful` in your private worker environment. The benchmark used `MODEL_ID=gemini-3.5-flash-lite`. Rebuild with `uv run --frozen python scripts/bootstrap.py`.

Send these three messages in one new conversation, draining after each message. The regression tests exercise this sequence without a model call.

| Message | Expected result |
| --- | --- |
| Not sure about my budget | Midan asks for the total price limit. |
| Two bedrooms | Midan saves the bedroom count and keeps the budget open in review. |
| Budget 10m | Midan records EGP 10 million and asks for the district. |

The last message must name the budget. A bare “10m” after an interruption has lost the context of the original question. An unrelated deposit amount leaves the budget open too.

The worker rebuilds the outstanding decisions from consecutive review events, the preceding clarification if delivered, and the quotes saved with those events. It checks evidence in reverse order so a value supplied before a dispute cannot settle it. Each open decision needs a later answer, and an installment needs both its amount and frequency. Conflicts require explicit corrections. Successful recovery closes earlier reviews while preserving their original reasons. Manual holds and opt-outs cannot be cleared by another buyer message.

The stricter checks can reject useful details in a compound reply. See the [partial benchmark](../reports/stateful.md) before choosing this policy.

## Selective clarification

To try Phase 20, configure the Gemini connection as above, then set these values in the private worker environment and rebuild with `uv run --frozen python scripts/bootstrap.py`.

```dotenv
EXTRACT_MODE=hybrid
HYBRID_POLICY=selective
MODEL_ID=gemini-3.5-flash-lite
```

Try a fresh conversation. Drain the queue after each message so the buyer receives the question before replying.

| Buyer message | What Midan does |
| --- | --- |
| Fifth Settlement. Not sure about my budget. | Saves the district and asks for the total budget. |
| 10m. 1m upfront. Two bedrooms | Applies EGP 10 million to the budget, records the deposit and bedroom count, then asks for the next missing detail. |

Only a delivered question gives a short reply its meaning. A queued question cannot turn “10m” into a price cap. When the buyer asks about installments without naming an amount or frequency, the answer needs both. A second unclear reply goes to a consultant.

The worker checks complete local parses first. For harder turns it can request a single Gemini extraction, check each quote and look for an independent requirement the model may have skipped. It rechecks the clarification against the saved profile before committing changes. Doubt, disputed payments and unsupported conditions can still require review. See the [comparison](../reports/selective.md) for measured limits.

## Adaptive qualification

Phase 19 starts with the same Gemini prompt and field checks as Phase 17. When a reply looks incomplete, Midan can ask the semantic prompt for a second interpretation. The second pass sees the buyer’s messages without the first model’s proposed answer.

Configure the provider URL and key privately in the Compose `.env`, then set

```dotenv
EXTRACT_MODE=hybrid
HYBRID_POLICY=adaptive
MODEL_ID=gemini-3.5-flash-lite
```

Run `uv run --frozen python scripts/bootstrap.py` to rebuild. Use synthetic messages only. Requests include earlier buyer messages and may incur charges. Each model-led turn can use up to two requests. Calibration was measured with the model above. A different model or prompt needs a new calibration check.

### How to read an adaptive decision

The worker logs `primary_band`, `evidence_confidence`, `fallback` and `fallback_used` on scored turns. The score estimates how often the verified facts cover new buyer information. It says nothing about purchasing intent, affordability or the chance of a booking.

| Example | Expected behavior |
|---|---|
| “Fifth Settlement. Budget 10m.” | If both facts verify, ask about bedrooms using one model call. |
| The first pass verifies only the district | Request a second interpretation. Accept the budget only with consistent, independently verified evidence. |
| “I will confirm my budget tomorrow.” followed by “Budget 10m.” | A second pass can link the answer to the deferral. The worker rechecks that link and the remaining requirements under the conversation lock. |
| “Budget 10m if approved.” | Leave the condition for a consultant. Confidence cannot waive it. |

The [routing policy](../src/desk/adaptive.py) requests a second interpretation below 85% on eligible turns. A verified answer to an earlier deferral can also need a link even if the current facts are clear. Local replies, targeted clarifications and blocked requirements have separate checks. A disagreement, timeout or unverified extra condition cannot authorize a viewing.

See [how the scores were calibrated](../evals/README.md#phase-19-adaptive-routing) and [the independent evaluation](../reports/adaptive.md). Use `HYBRID_POLICY=reasoning` to run Phase 17 alone.

## Semantic qualification

Phase 18 is an opt-in experiment. To try it, configure the private provider URL, model ID and API key in the Compose `.env` and set

```dotenv
EXTRACT_MODE=hybrid
HYBRID_POLICY=semantic
```

Rebuild with `uv run --frozen python scripts/bootstrap.py`. Use synthetic messages only. The provider receives earlier buyer messages together with the current turn. Requests can incur charges.

The [semantic prompt](../prompts/semantic.txt) requests three arrays. The [validator](../src/desk/semantic.py) checks each before using it.

| Array | Example | How Midan uses it |
|---|---|---|
| `facts` | “Budget 10m” | Verify the quoted price and check for a conflicting earlier limit. |
| `issues` | “I will confirm my budget tomorrow” | Keep the budget open. Conditional or unsupported requirements require human review. |
| `resolutions` | A new budget linked to that earlier sentence | Check the previous message, confirmed fields and any remaining objections before releasing a hold. |

Try “Fifth Settlement. I will confirm my budget tomorrow.” followed by “Budget 10m”. A verified link can clear the deferred budget and let Midan ask about bedrooms. Add “Must have a pool” to the first message in a new conversation. The buyer’s budget cannot settle that condition. Live output can vary.

The model has no booking permissions. Local checks still handle opt-outs and short answers to delivered questions. Phase 17 scored higher on the [fresh comparison](../reports/semantic.md). To use it, select `HYBRID_POLICY=reasoning` and rebuild.

## Model-led conversation recovery

To try Phase 17, configure the provider URL, model ID and API key in the private Compose `.env`. Set the following values and rebuild with `uv run --frozen python scripts/bootstrap.py`.

```dotenv
EXTRACT_MODE=hybrid
HYBRID_POLICY=reasoning
```

Use synthetic conversations only. The provider receives the current message and earlier buyer messages, and requests can incur charges. The policy uses the same Gemini extraction prompt as Phase 16. Python reconciles Gemini’s proposed facts with the last delivered question and previously verified evidence. The model cannot book a visit or release a hold on its own.

Try each example in a separate conversation.

| First message | Follow-up | What to check |
|---|---|---|
| My family is looking in Fifth Settlement. Installment 275k. | Monthly | When the district is verified and Midan asks for frequency, the amount and frequency retain separate source messages. |
| 2 or 3 bedrooms | 3. My budget 10m | Midan can use the answer and the model’s verified budget together. |
| My family is looking in Fifth Settlement. Not sure about my budget. | My budget 10m | A single deferred limit can clear review if all earlier clauses are accounted for. |
| Fifth Settlement must be pet friendly. Not sure about my budget. | My budget 10m | The unsupported condition keeps the inquiry with a consultant. |

Model output can vary. A short answer only has context after the corresponding question was sent. A later message cannot automatically release a failed provider request or an unresolved manual hold.

## Targeted clarification

For Phase 16, configure the model URL, ID and key in the private Compose `.env` and set

```dotenv
EXTRACT_MODE=hybrid
HYBRID_POLICY=clarify
```

Run `uv run --frozen python scripts/bootstrap.py` to rebuild. Use synthetic messages only. The model can receive earlier buyer messages along with the current turn, and provider charges may apply.

Try “مقدم ١٥٪” in a new conversation. Midan asks for the down payment in pounds. Reply “١.٢ مليون” to supply the limit. For “2 or 3 bedrooms”, the next reply can be as short as “3”. Only a delivered question supplies that context, and it expires after one reply.

The policy checks the rest of the message before asking about one uncertain requirement. It keeps installment amount and frequency together. A buyer who deferred one decision can later volunteer an explicit answer. Midan checks that the other requirements still agree and holds unsupported conditions or conflicting replies for a consultant. Booking still requires human approval.

## AI-first qualification

For a synthetic demo, set the following values in your private Compose `.env` alongside the configured model URL, model ID and key. Rebuild the API with `uv run --frozen python scripts/bootstrap.py`.

```dotenv
EXTRACT_MODE=hybrid
HYBRID_POLICY=ai_first
```

This sends the current inquiry and earlier buyer messages to the configured provider. Requests can incur charges. Use synthetic messages only. Opt-outs are processed at intake. The conversation handler can answer greetings, interpret short replies to an outstanding question and request clarification locally.

For other messages, Gemini proposes quoted facts first. Python checks [money and cadence](../src/desk/risk_money.py) separately from [housing, handover and visit intent](../src/desk/risk_home.py). It repeats the checks before writing evidence. An unknown amount, unverified constraint, conflicting claim, incomplete provider response or unsupported requirement can hold the conversation. A later restatement alone cannot release an unidentified dispute.

Try sending “Two bedrooms in Fifth Settlement. Price cap 10.5m, 1m upfront. 290k quarterly. Keys by end of 2029. I want to visit.” In a new conversation, replace “290k quarterly” with “290k quarterly is too much”. The second buyer needs review. Live model output can vary. The model has no booking permissions.

To return to the local-first hybrid, set `HYBRID_POLICY=local_first` and rebuild. To run without a provider, use `EXTRACT_MODE=replay`.

## Hybrid qualification

Hybrid mode runs the same rules extractor used for the baseline. It checks whether the proposed fields cover the message, including financial amounts and viewing intent. A supported message such as `280k quarterly` can be processed locally. Certain risky inputs, including instructions to override the system, go straight to a consultant.

For unresolved turns, the model receives the current inquiry and earlier buyer messages. The [qualification prompt](../prompts/qualify.txt) asks for typed facts, exact quotes from the current message and an `unresolved` flag. A true flag keeps the proposal under review. A false flag still requires [Python verification](../src/desk/grounding.py). The worker repeats the evidence checks when it writes the profile. Opt-outs are handled at intake.

For example, Gemini can select “9.3m” from “Our purchase budget tops out at 9.3m for the apartment.” Python checks that the amount is EGP 9,300,000 and the surrounding words identify a purchase budget. “9.3m exceeds my budget” fails that check. An installment and its frequency must have support in the same clause. Unsupported terms, conflicting details and model failures can all cause review.

For example, a buyer initially gives a budget of EGP 10 million, then writes “Budget 11m. 2 beds”. Midan keeps the original budget, saves the two-bedroom requirement and pauses follow-up. A consultant can confirm the revised budget using the quote “11m”. Midan checks the submitted and stored facts together and prevents changes to saved evidence.

An automatic review can clear when a buyer restates all eight required fields in one validated turn. A change to a confirmed value still needs an explicit correction. If the first message contains only an amount like “260k”, the next message can clarify it with “260000 quarterly”. The same amount must appear in exactly one validated financial role. An unrelated short reply cannot release the hold.

The worker closes superseded evidence reviews in the same transaction and retains their original reasons and quotes. Manual holds and opt-outs cannot be cleared this way. A consultant still approves any viewing offer.

To try this locally, set `EXTRACT_MODE=hybrid` and the three model variables in your private Compose `.env`. Run `uv run --frozen python scripts/bootstrap.py` to apply migration 004 and rebuild the API. The UI shows the configured mode. The replay buttons are available only in replay mode. Model requests can incur charges. Never use this demonstration with customer records.

## Try a guided conversation

Start a new buyer simulation in hybrid mode. Send one message per row and wait for the reply. This example stays local. The model handles less structured language.

| Buyer | What Midan does |
|---|---|
| Fifth Settlement | Asks how many bedrooms |
| ٢ | Asks about total budget |
| 10m | Asks about the down payment |
| 1m | Asks for the installment and frequency |
| quarterly | Asks for the amount and frequency in one reply |
| 280k quarterly | Asks for the handover deadline |
| before 2029 | Asks about an in-person viewing |
| yes | Sends the qualified inquiry to a consultant for approval |

The worker saves the field with each delivered question in one transaction. Only the immediately preceding question in the same conversation can supply context. The worker rechecks the missing field against the confirmed profile before saving an answer. The consultant sees the question beside the buyer’s original words.

For a bedroom range, two budgets, an incomplete payment, a year without a deadline or an uncertain viewing preference, Midan can ask one more specific question. If the buyer still leaves that field unresolved, the conversation goes to review. The worker never combines an amount and frequency from separate replies. Stop requests take precedence.

See the [dialogue comparison](../reports/dialogue.md) and [how to reproduce it](../evals/README.md#dialogue-benchmark).

## Recovering a buyer brief

In hybrid mode, send these two messages in the same conversation. Wait for the first message to finish processing.

1. “Two bedrooms in Fifth Settlement. Price cap 10.5m, 1m upfront. 290k quarterly. Keys by end of 2029. Maybe a visit.”
2. “عايز أعاين”

The first message supplies seven verified fields. The uncertain viewing preference puts the inquiry into review. The second message confirms an in-person visit. The worker records the eighth fact against that message, closes the evidence review and leaves the viewing for consultant approval. The n8n integration test checks both event states and the seven-plus-one evidence split.

The same recovery path handles a choice between bedroom counts, a percentage replaced by an absolute deposit, and an installment restated with its frequency. It checks the new answer against the original issue and any earlier verified details. A conflicting budget requires an explicit correction. Multiple outstanding reviews cannot be dismissed with a single short answer. Manual holds and opt-outs stay in force.

Only the first clause of a compound answer can borrow a delivered question. For example, after a handover question, “By December 2029, I'd like a visit” supplies a deadline and a separate viewing request. The parser treats an explicit “by” month or year as the end of that period. The consultant can inspect both original quotes.
