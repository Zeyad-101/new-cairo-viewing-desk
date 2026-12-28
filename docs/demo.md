# Book a model apartment viewing

[Watch the captioned walkthrough](media/viewing.mp4) or follow these steps after [local setup](local-intake.md). The video uses the running application with fictional data. Dates depend on the next two Saturdays in Cairo.

## Try both sides

1. Open [Midan](http://127.0.0.1:18080/) and choose **Open consultant inbox**. **Load examples** adds four prepared conversations directly to the queue. Choose **New inquiry** to exercise the webhook yourself.
2. Choose the first Arabic suggestion and send it. Wait for a question about the payment amount and frequency. Select the suggested reply of EGP 280,000 per quarter and send it. Replay mode matches the original punctuation and turn order.
3. Go to **Inquiries**, find the new buyer by their latest message and select **Assign to me**. Click the evidence beside the quarterly limit. Compare A and B in **Payment comparison**.
4. Pick an available Saturday for A and choose **Approve offer**. Select **Open buyer view**, choose the time and **Confirm viewing**. Return to the inquiry to check the reservation and expand **Event history**.
5. To exercise a different outcome, start another inquiry and send `stop`. The queue should show **Contact stopped**. A request to change an existing reservation goes to a consultant. Rescheduling is manual.

## What the retry demonstrates

The recording uses Playwright to discard the first response after the server accepts the booking. The browser retries with the original event ID. Both requests returned the same booking ID. A database check found one booking and one confirmation for the filmed buyer.

The [integration suite](../tests/test_flows.py) also tests retries across an API restart in all three language groups. The [reservation tests](../tests/test_reservations.py) cover competing selections. These are workflow tests using a local calendar.

## Reset just the examples

The following PowerShell command deletes the four seeded threads (NC-104 through NC-107) and their messages, decisions, offers and bookings. It leaves newly created inquiries, the calendar, credentials and workflows intact. Close any open example tabs before running it.

```powershell
Get-Content -Raw scripts/reset_examples.sql | docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U desk -d desk
```

Choose **Load examples** to recreate the four threads. To stop the stack and keep all data, use `docker compose stop`. To resume it, run `docker compose up -d --wait`. Run bootstrap again when upgrading the project or extending the viewing calendar.

## English transcript

| Time | Caption |
|---|---|
| 0:00 | Dina opens the New Cairo queue. These inquiries are synthetic. |
| 0:05 | The Ready filter shows buyers who qualify for a viewing offer. |
| 0:09 | Start a new inquiry. Replay mode uses prepared messages. |
| 0:15 | The buyer wants two bedrooms in Fifth Settlement and a Saturday visit. |
| 0:21 | They have EGP 10 million, with 1 million down. Handover must be before 2029. |
| 0:27 | The desk asks how much they can pay and whether that is monthly or quarterly. |
| 0:35 | The buyer replies in Arabic. “At most EGP 280,000 every three months.” |
| 0:41 | The consultant finds this inquiry in the queue and claims it for follow-up. |
| 0:47 | Each confirmed value links to the buyer’s own words, including “every three months.” |
| 0:55 | A and B both cost EGP 9.8 million and require EGP 980,000 down. |
| 1:01 | A spreads the balance over 32 quarters. EGP 275,625 leaves EGP 4,375 to spare. |
| 1:08 | B allows only 28 quarters. Each payment exceeds the limit by EGP 35,000. |
| 1:15 | Dina selects Saturday at 11 a.m. Cairo time and approves the offer for A. |
| 1:22 | The offer is sent. The buyer still needs to confirm the time. |
| 1:29 | In the buyer view, the offer lists the apartment, location and time. |
| 1:35 | The buyer chooses 11 a.m. Playwright drops the first response after acceptance. |
| 1:41 | Retrying with the same details sends the same event ID. |
| 1:46 | Both requests returned the same booking ID. |
| 1:50 | The desk shows one reservation for the model apartment in Room A. |
| 1:55 | Event history shows both messages and Dina’s claim at revision 3. |

## Walkthrough timestamps

| Time | What happens |
|---|---|
| 0:00 | The consultant checks the queue for inquiries that need a reply. |
| 0:15 | A buyer asks in Arabic for a two-bedroom apartment in the Fifth Settlement and a Saturday viewing. |
| 0:35 | The desk asks about installments. The buyer sets a quarterly cap of EGP 280,000. |
| 0:55 | The consultant checks the original words and compares the two schedules. Only A fits the quarterly cap. |
| 1:15 | The consultant approves viewing times for the model apartment. The times remain available until selection. |
| 1:35 | The buyer picks 11 a.m. Playwright drops the first response. Retrying returns the same booking ID. |
| 1:50 | The consultant checks the event history and sees one confirmed appointment. |
