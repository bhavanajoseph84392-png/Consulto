ALTER TABLE public.transcripts DROP CONSTRAINT IF EXISTS transcripts_source_external_id_key;
ALTER TABLE public.transcripts DROP CONSTRAINT IF EXISTS transcripts_meeting_source_external_id_key;
ALTER TABLE public.transcripts ADD CONSTRAINT transcripts_meeting_source_external_id_key UNIQUE (meeting_id, source, external_id);
