# New Cairo viewing desk

Start the [local stack](local-intake.md) with the [viewing migration](viewings.md) applied. Open [Midan](http://127.0.0.1:18080/) on this workstation or use [port 8000](http://127.0.0.1:8000/) on a default installation.

## Try a viewing

1. Choose **Open consultant inbox**. In replay mode, **Load examples** creates four fictional conversations with stable IDs. Loading them again preserves your changes.
2. Open **NC-104**. The buyer has EGP 280,000 per quarter. Apartment A fits by EGP 4,375. Apartment B would cost EGP 35,000 more than the quarterly limit.
3. Select **Assign to me**, then choose one or more available Cairo times and **Approve offer**. Approval does not reserve a time.
4. Use **Open buyer view**, select a time, and choose **Confirm viewing**. Return through **Inquiries** to check the booking. Another buyer competing for the same time must refresh and choose a remaining option.

## Try a correction

Start a new inquiry and send the suggested Arabic message. Send the quarterly limit from the next suggestion. Enter “250k quarterly” as a new turn. This wording has no matching replay, so it goes to review.

Open the conversation in the consultant inbox. In **Check buyer evidence**, enter installment 250000 with quote “250k” and frequency quarterly with quote “quarterly”. Give a reason and recheck eligibility. Apartment A should now exceed the limit by EGP 25,625.

## Boundaries

The local demo uses signed cookies scoped to the consultant and buyer paths. Both roles can be used in the same browser. Opening another buyer replaces the current buyer session. Demo entry is intentionally available to anyone on this workstation. Keep it on loopback and use fictional messages only.

The simulator currently uses the local intake and extraction functions directly. In [replay mode](extraction.md) it needs no provider credentials. The n8n webhook is planned for Phase 7.

For browser tests install Chromium with `uv run --locked playwright install chromium`. Then run `uv run --locked --env-file .env pytest tests/test_desk.py -q` using the separate test database.
