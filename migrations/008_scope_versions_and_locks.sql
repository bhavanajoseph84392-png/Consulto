CREATE TABLE IF NOT EXISTS public.scope_versions (
    id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    agency_id uuid NOT NULL REFERENCES public.agencies(id) ON DELETE CASCADE,
    lead_id uuid NOT NULL REFERENCES public.leads(id) ON DELETE CASCADE,
    version_number integer NOT NULL DEFAULT 1,
    sections_json jsonb NOT NULL,
    edited_by uuid REFERENCES public.users(id),
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE IF NOT EXISTS public.scope_locks (
    lead_id uuid PRIMARY KEY REFERENCES public.leads(id) ON DELETE CASCADE,
    agency_id uuid NOT NULL REFERENCES public.agencies(id) ON DELETE CASCADE,
    sales_locked boolean NOT NULL DEFAULT false,
    tech_locked boolean NOT NULL DEFAULT false,
    version_number integer NOT NULL DEFAULT 1,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);

ALTER TABLE public.scope_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scope_locks ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS agency_scope_versions ON public.scope_versions;
CREATE POLICY agency_scope_versions ON public.scope_versions
    USING (agency_id = public.current_agency_id())
    WITH CHECK (agency_id = public.current_agency_id());

DROP POLICY IF EXISTS agency_scope_locks ON public.scope_locks;
CREATE POLICY agency_scope_locks ON public.scope_locks
    USING (agency_id = public.current_agency_id())
    WITH CHECK (agency_id = public.current_agency_id());

GRANT SELECT, INSERT, UPDATE, DELETE ON public.scope_versions, public.scope_locks TO consulto_app;
