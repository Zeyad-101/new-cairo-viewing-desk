# Buyer qualification

The intake API checks for an opt-out before queuing a message. For other messages the qualification library expects **proposed facts** and the original event. It does not extract facts from unrestricted chat text.

## Following one inquiry

In the [New Cairo example](research/new-cairo.md), the first message gives the budget and deposit. The buyer asks about Saturday. Store Saturday as a preference. There is no reservation.

| Buyer reply | Confirmed quarterly limit | Decision |
| --- | ---: | --- |
| No payment details yet | Unknown | Ask for amount and frequency together |
| ٢٨٠ ألف كل ٣ شهور بالكتير | EGP 280,000 | A fits with EGP 4,375 to spare |
| actually 250k quarterly | EGP 250,000 | A exceeds the limit by EGP 25,625 |
| وقف الرسائل | Suppressed | Cancel pending work and block simulator replies |

## Worker contract

1. Under the worker's transaction and after checking event order and lease ownership, call `record_turn(conn, event_id, facts)`. The original message comes from PostgreSQL. The helper checks evidence against that text and stores the quote with the normalized value. A conflicting change without a supported correction returns a review flag. Strict extraction discards a disputed turn. The [field-level hybrid](extraction.md#field-level-evidence-recovery) can retain independently verified facts while holding the conversation for review.
2. Call `decide(profile, units)` with the inventory records as a list. Use `action` for routing, `missing_field` for the next question and `assessments` for per-unit reasons. A missing frequency and a missing payment amount share the `installment_max` question.
3. Persist the returned action and finish the event in that same transaction. Use `emit_once` for any simulator output with a stable key per message. A false return means no message was inserted.

The six actions in priority order are `stopped`, `review`, `ask`, `no_match`, `ready` and `nurture`. A ready buyer still needs an agent-approved offer and a separate slot selection.

The supported district is Fifth Settlement. Numbers without an explicit currency use the demo's EGP convention. Language checks use a limited set of Egyptian Arabic and English expressions. Keep the simulator isolated from real delivery channels. Unrecognized opt-out wording can still be missed.

Use the [local database setup](local-intake.md) and run `uv run --locked --env-file .env pytest -q` to exercise the examples, including concurrent intake and late writes after opt-out.
