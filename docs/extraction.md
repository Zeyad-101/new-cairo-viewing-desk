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

Include a label or frequency with each amount. For example, “1m down” identifies the deposit and “280k quarterly” identifies a recurring limit. A bare “1m” goes to review even in a follow-up because the extractor receives buyer turns only.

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

## Hybrid qualification

Hybrid mode runs the same rules extractor used for the baseline. It checks whether the proposed fields cover the message, including financial amounts and viewing intent. A supported message such as `280k quarterly` can be processed locally. Certain risky inputs, including instructions to override the system, go straight to a consultant.

For unresolved turns, the model receives the original buyer message and prior buyer messages. It proposes facts and exact quotes. The [field validator](../src/desk/partial.py) checks each quote against the current message. An installment and its frequency must be supported together. Missing evidence, conflicting details and model errors can all cause review. Opt-outs are handled at intake.

For example, a buyer initially gives a budget of EGP 10 million, then writes “Budget 11m. 2 beds”. Midan keeps the original budget, saves the two-bedroom requirement and pauses follow-up. A consultant can confirm the revised budget using the quote “11m”. Midan checks the submitted and stored facts together and prevents changes to saved evidence.

An automatic review can clear when a buyer restates all eight required fields in one validated turn. A change to a confirmed value still needs an explicit correction. If the first message contains only an amount like “260k”, the next message can clarify it with “260000 quarterly”. The same amount must appear in exactly one validated financial role. An unrelated short reply cannot release the hold.

The worker closes superseded evidence reviews in the same transaction and retains their original reasons and quotes. Manual holds and opt-outs cannot be cleared this way. A consultant still approves any viewing offer.

To try this locally, set `EXTRACT_MODE=hybrid` and the three model variables in your private Compose `.env`. Rebuild the API with the command above. The UI shows the configured mode. The replay buttons are available only in replay mode. Model requests can incur charges. Never use this demonstration with customer records.

The [recovery comparison](../reports/recovery.md) runs independently of Docker. See [how to reproduce it](../evals/README.md#review-recovery).
