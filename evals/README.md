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
