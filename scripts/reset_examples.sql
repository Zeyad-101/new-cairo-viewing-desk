-- Restrict deletion to the four examples created by the consultant inbox.
BEGIN;
CREATE TEMP TABLE demo_ids (id text PRIMARY KEY) ON COMMIT DROP;
INSERT INTO demo_ids
SELECT c.id FROM conversations c
JOIN events e ON e.conversation_id = c.id AND e.sequence = 1
WHERE c.id IN ('NC-104','NC-105','NC-106','NC-107')
  AND e.event_id = 'sample-' || c.id || '-0'
FOR UPDATE OF c;

DELETE FROM bookings WHERE conversation_id IN (SELECT id FROM demo_ids);
DELETE FROM offer_slots WHERE offer_id IN
    (SELECT id FROM offers WHERE conversation_id IN (SELECT id FROM demo_ids));
DELETE FROM offers WHERE conversation_id IN (SELECT id FROM demo_ids);
DELETE FROM audit WHERE conversation_id IN (SELECT id FROM demo_ids);
DELETE FROM messages WHERE conversation_id IN (SELECT id FROM demo_ids);
DELETE FROM facts WHERE event_id IN
    (SELECT event_id FROM events WHERE conversation_id IN (SELECT id FROM demo_ids));
DELETE FROM events WHERE conversation_id IN (SELECT id FROM demo_ids);
DELETE FROM conversations WHERE id IN (SELECT id FROM demo_ids);
COMMIT;
