CREATE TABLE public.do_not_email (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  agency_id uuid NOT NULL REFERENCES public.agencies(id) ON DELETE CASCADE,
  email text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (agency_id, email),
  CONSTRAINT do_not_email_lowercase CHECK (email = lower(email))
);

ALTER TABLE public.do_not_email ENABLE ROW LEVEL SECURITY;

CREATE POLICY agency_isolation ON public.do_not_email
  USING (agency_id = public.current_agency_id())
  WITH CHECK (agency_id = public.current_agency_id());