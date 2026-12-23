-- A question can provide context only if the worker actually emitted it.
-- Older messages deliberately stay untyped.
ALTER TABLE messages ADD COLUMN IF NOT EXISTS question_field text
    CHECK (kind = 'ask' AND question_field IN
        ('district', 'bedrooms', 'price_max', 'down_max', 'installment_max',
         'handover_by', 'wants_visit') OR question_field IS NULL);
ALTER TABLE messages ADD COLUMN IF NOT EXISTS clarification boolean NOT NULL DEFAULT false;
