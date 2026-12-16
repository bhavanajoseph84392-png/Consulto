--
-- PostgreSQL database dump
--

\restrict DWeGr3KBzu1tSpW9acWhSIJN82yxzUIz4IjRm6s4UYrBBJB17j0XDe0D43gnkDt

-- Dumped from database version 17.12
-- Dumped by pg_dump version 17.12

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: public; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA public;


--
-- Name: SCHEMA public; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON SCHEMA public IS 'standard public schema';


--
-- Name: user_role; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.user_role AS ENUM (
    'admin',
    'sales',
    'tech',
    'project_manager'
);


--
-- Name: current_agency_id(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.current_agency_id() RETURNS uuid
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path TO 'public'
    AS $$
  select agency_id from users where id = auth.uid()
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: agencies; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.agencies (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name text NOT NULL,
    plan text DEFAULT 'pro'::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT agencies_plan_check CHECK ((plan = ANY (ARRAY['pro'::text, 'max'::text])))
);


--
-- Name: ai_calls; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_calls (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    model_name text NOT NULL,
    input_tokens integer DEFAULT 0 NOT NULL,
    output_tokens integer DEFAULT 0 NOT NULL,
    cost numeric DEFAULT 0 NOT NULL,
    call_date timestamp with time zone DEFAULT now() NOT NULL,
    lead_or_project_id uuid
);


--
-- Name: ai_corrections; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_corrections (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    context_type text NOT NULL,
    ai_output text NOT NULL,
    corrected_output text NOT NULL,
    corrected_by uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: approvals; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.approvals (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    item_type text NOT NULL,
    item_id uuid NOT NULL,
    status text DEFAULT 'pending'::text NOT NULL,
    approved_by uuid,
    decided_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT approvals_item_type_check CHECK ((item_type = ANY (ARRAY['draft'::text, 'scope'::text, 'estimate'::text]))),
    CONSTRAINT approvals_status_check CHECK ((status = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text])))
);


--
-- Name: audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_logs (
    id bigint NOT NULL,
    agency_id uuid NOT NULL,
    user_id uuid,
    action text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: audit_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.audit_logs ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.audit_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: budget_conflicts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.budget_conflicts (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    meeting_id uuid NOT NULL,
    zoom_value numeric,
    fathom_value numeric,
    final_value numeric,
    status text DEFAULT 'pending_confirmation'::text NOT NULL,
    decided_by uuid,
    decided_at timestamp with time zone,
    CONSTRAINT budget_conflicts_status_check CHECK ((status = ANY (ARRAY['pending_confirmation'::text, 'confirmed'::text])))
);


--
-- Name: email_inboxes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.email_inboxes (
    email_id uuid NOT NULL,
    inbox_id uuid NOT NULL,
    received_at timestamp with time zone
);


--
-- Name: emails; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.emails (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    message_id text NOT NULL,
    thread_id text,
    lead_id uuid,
    sender text,
    subject text,
    body text,
    category text,
    received_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT emails_category_check CHECK ((category = ANY (ARRAY['new_lead'::text, 'lead_reply'::text, 'live_client'::text, 'payment'::text, 'not_important'::text, 'unclear'::text])))
);


--
-- Name: estimates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.estimates (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    feature_name text NOT NULL,
    project_details text,
    original_ai_estimate numeric,
    updated_hours numeric,
    correction_id uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: follow_up_settings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.follow_up_settings (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    follow_up_days integer[] DEFAULT '{1,3,5}'::integer[] NOT NULL
);


--
-- Name: follow_up_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.follow_up_templates (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    name text NOT NULL,
    day_offset integer NOT NULL,
    body text NOT NULL,
    active boolean DEFAULT true NOT NULL,
    CONSTRAINT follow_up_templates_day_offset_check CHECK ((day_offset = ANY (ARRAY[1, 3, 5])))
);


--
-- Name: follow_ups; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.follow_ups (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    lead_id uuid NOT NULL,
    proposal_sent_at timestamp with time zone NOT NULL,
    due_at timestamp with time zone NOT NULL,
    days_after integer NOT NULL,
    status text DEFAULT 'scheduled'::text NOT NULL,
    cancelled_reason text,
    CONSTRAINT follow_ups_days_after_check CHECK ((days_after = ANY (ARRAY[1, 3, 5]))),
    CONSTRAINT follow_ups_status_check CHECK ((status = ANY (ARRAY['scheduled'::text, 'sent'::text, 'cancelled'::text])))
);


--
-- Name: google_sheets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.google_sheets (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    sheet_id text NOT NULL,
    name text
);


--
-- Name: inboxes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.inboxes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    email_address text NOT NULL,
    provider text NOT NULL,
    encrypted_credential bytea,
    CONSTRAINT inboxes_provider_check CHECK ((provider = ANY (ARRAY['gmail'::text, 'imap'::text, 'pop'::text, 'smtp'::text])))
);


--
-- Name: integrations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.integrations (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    user_id uuid NOT NULL,
    provider text NOT NULL,
    encrypted_token bytea NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT integrations_provider_check CHECK ((provider = ANY (ARRAY['fathom'::text, 'zoom'::text, 'google_calendar'::text])))
);


--
-- Name: invitations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.invitations (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    email text NOT NULL,
    role public.user_role NOT NULL,
    token_hash text NOT NULL,
    invited_by uuid,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: invoices; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.invoices (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    invoice_id text NOT NULL,
    payment_status text DEFAULT 'unpaid'::text NOT NULL,
    CONSTRAINT invoices_payment_status_check CHECK ((payment_status = ANY (ARRAY['unpaid'::text, 'paid'::text, 'void'::text])))
);


--
-- Name: leads; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.leads (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    full_name text,
    company text,
    email text,
    phone text,
    status text DEFAULT 'new'::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT leads_status_check CHECK ((status = ANY (ARRAY['new'::text, 'active'::text, 'client'::text, 'not_interested'::text])))
);


--
-- Name: lessons; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.lessons (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    description text NOT NULL,
    reason text,
    draft_type text,
    correction_id uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    created_by uuid,
    status text DEFAULT 'active'::text NOT NULL,
    CONSTRAINT lessons_status_check CHECK ((status = ANY (ARRAY['active'::text, 'inactive'::text])))
);


--
-- Name: meeting_points; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.meeting_points (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    meeting_id uuid NOT NULL,
    transcript_id uuid,
    category text NOT NULL,
    statement text NOT NULL,
    speaker text,
    source_timestamp text,
    status text DEFAULT 'pending'::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT meeting_points_category_check CHECK ((category = ANY (ARRAY['timeline'::text, 'budget'::text, 'feature'::text, 'technical'::text, 'scope'::text, 'risk'::text]))),
    CONSTRAINT meeting_points_status_check CHECK ((status = ANY (ARRAY['pending'::text, 'confirmed'::text, 'rejected'::text])))
);


--
-- Name: meetings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.meetings (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    lead_id uuid,
    calendar_event_id text,
    title text,
    starts_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: price_rules; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.price_rules (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    hourly_rate numeric NOT NULL,
    taxes numeric DEFAULT 0 NOT NULL,
    discount_limits numeric DEFAULT 0 NOT NULL
);


--
-- Name: review_requests; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.review_requests (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    project_completion_date date,
    review_schedule date,
    review_site text,
    last_request_date date,
    client_response text
);


--
-- Name: scope_of_work; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.scope_of_work (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    lead_id uuid NOT NULL,
    meeting_id uuid,
    section text NOT NULL,
    content text,
    edited_by uuid,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT scope_of_work_section_check CHECK ((section = ANY (ARRAY['overview'::text, 'client_requirements'::text, 'out_of_scope'::text, 'open_questions'::text, 'budget'::text, 'timeline'::text])))
);


--
-- Name: script_library; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.script_library (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    agency_id uuid NOT NULL,
    script_name text NOT NULL,
    purpose text,
    input text,
    output text,
    status text DEFAULT 'active'::text NOT NULL,
    CONSTRAINT script_library_status_check CHECK ((status = ANY (ARRAY['active'::text, 'inactive'::text])))
);


--
-- Name: sheet_access; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sheet_access (
    user_id uuid NOT NULL,
    sheet_id uuid NOT NULL
);


--
-- Name: transcripts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.transcripts (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    meeting_id uuid NOT NULL,
    source text NOT NULL,
    external_id text,
    starts_at timestamp with time zone,
    raw_text text,
    CONSTRAINT transcripts_source_check CHECK ((source = ANY (ARRAY['zoom'::text, 'fathom'::text])))
);


--
-- Name: user_inboxes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_inboxes (
    user_id uuid NOT NULL,
    inbox_id uuid NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id uuid NOT NULL,
    agency_id uuid NOT NULL,
    full_name text,
    email text NOT NULL,
    phone text,
    role public.user_role DEFAULT 'sales'::public.user_role NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: agencies agencies_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.agencies
    ADD CONSTRAINT agencies_pkey PRIMARY KEY (id);


--
-- Name: ai_calls ai_calls_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_calls
    ADD CONSTRAINT ai_calls_pkey PRIMARY KEY (id);


--
-- Name: ai_corrections ai_corrections_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_corrections
    ADD CONSTRAINT ai_corrections_pkey PRIMARY KEY (id);


--
-- Name: approvals approvals_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.approvals
    ADD CONSTRAINT approvals_pkey PRIMARY KEY (id);


--
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);


--
-- Name: budget_conflicts budget_conflicts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget_conflicts
    ADD CONSTRAINT budget_conflicts_pkey PRIMARY KEY (id);


--
-- Name: email_inboxes email_inboxes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_inboxes
    ADD CONSTRAINT email_inboxes_pkey PRIMARY KEY (email_id, inbox_id);


--
-- Name: emails emails_agency_id_message_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails
    ADD CONSTRAINT emails_agency_id_message_id_key UNIQUE (agency_id, message_id);


--
-- Name: emails emails_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails
    ADD CONSTRAINT emails_pkey PRIMARY KEY (id);


--
-- Name: estimates estimates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estimates
    ADD CONSTRAINT estimates_pkey PRIMARY KEY (id);


--
-- Name: follow_up_settings follow_up_settings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.follow_up_settings
    ADD CONSTRAINT follow_up_settings_pkey PRIMARY KEY (id);


--
-- Name: follow_up_templates follow_up_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.follow_up_templates
    ADD CONSTRAINT follow_up_templates_pkey PRIMARY KEY (id);


--
-- Name: follow_ups follow_ups_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.follow_ups
    ADD CONSTRAINT follow_ups_pkey PRIMARY KEY (id);


--
-- Name: google_sheets google_sheets_agency_id_sheet_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_sheets
    ADD CONSTRAINT google_sheets_agency_id_sheet_id_key UNIQUE (agency_id, sheet_id);


--
-- Name: google_sheets google_sheets_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_sheets
    ADD CONSTRAINT google_sheets_pkey PRIMARY KEY (id);


--
-- Name: inboxes inboxes_agency_id_email_address_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inboxes
    ADD CONSTRAINT inboxes_agency_id_email_address_key UNIQUE (agency_id, email_address);


--
-- Name: inboxes inboxes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inboxes
    ADD CONSTRAINT inboxes_pkey PRIMARY KEY (id);


--
-- Name: integrations integrations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.integrations
    ADD CONSTRAINT integrations_pkey PRIMARY KEY (id);


--
-- Name: integrations integrations_user_id_provider_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.integrations
    ADD CONSTRAINT integrations_user_id_provider_key UNIQUE (user_id, provider);


--
-- Name: invitations invitations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT invitations_pkey PRIMARY KEY (id);


--
-- Name: invitations invitations_token_hash_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT invitations_token_hash_key UNIQUE (token_hash);


--
-- Name: invoices invoices_invoice_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invoices
    ADD CONSTRAINT invoices_invoice_id_key UNIQUE (invoice_id);


--
-- Name: invoices invoices_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invoices
    ADD CONSTRAINT invoices_pkey PRIMARY KEY (id);


--
-- Name: leads leads_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.leads
    ADD CONSTRAINT leads_pkey PRIMARY KEY (id);


--
-- Name: lessons lessons_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lessons
    ADD CONSTRAINT lessons_pkey PRIMARY KEY (id);


--
-- Name: meeting_points meeting_points_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.meeting_points
    ADD CONSTRAINT meeting_points_pkey PRIMARY KEY (id);


--
-- Name: meetings meetings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.meetings
    ADD CONSTRAINT meetings_pkey PRIMARY KEY (id);


--
-- Name: price_rules price_rules_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.price_rules
    ADD CONSTRAINT price_rules_pkey PRIMARY KEY (id);


--
-- Name: review_requests review_requests_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.review_requests
    ADD CONSTRAINT review_requests_pkey PRIMARY KEY (id);


--
-- Name: scope_of_work scope_of_work_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.scope_of_work
    ADD CONSTRAINT scope_of_work_pkey PRIMARY KEY (id);


--
-- Name: script_library script_library_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.script_library
    ADD CONSTRAINT script_library_pkey PRIMARY KEY (id);


--
-- Name: sheet_access sheet_access_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sheet_access
    ADD CONSTRAINT sheet_access_pkey PRIMARY KEY (user_id, sheet_id);


--
-- Name: transcripts transcripts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.transcripts
    ADD CONSTRAINT transcripts_pkey PRIMARY KEY (id);


--
-- Name: transcripts transcripts_source_external_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.transcripts
    ADD CONSTRAINT transcripts_source_external_id_key UNIQUE (source, external_id);


--
-- Name: user_inboxes user_inboxes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_inboxes
    ADD CONSTRAINT user_inboxes_pkey PRIMARY KEY (user_id, inbox_id);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: leads_agency_email_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX leads_agency_email_key ON public.leads USING btree (agency_id, lower(email)) WHERE (email IS NOT NULL);


--
-- Name: ai_calls ai_calls_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_calls
    ADD CONSTRAINT ai_calls_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: ai_corrections ai_corrections_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_corrections
    ADD CONSTRAINT ai_corrections_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: ai_corrections ai_corrections_corrected_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_corrections
    ADD CONSTRAINT ai_corrections_corrected_by_fkey FOREIGN KEY (corrected_by) REFERENCES public.users(id);


--
-- Name: approvals approvals_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.approvals
    ADD CONSTRAINT approvals_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: approvals approvals_approved_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.approvals
    ADD CONSTRAINT approvals_approved_by_fkey FOREIGN KEY (approved_by) REFERENCES public.users(id);


--
-- Name: audit_logs audit_logs_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: audit_logs audit_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: budget_conflicts budget_conflicts_decided_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget_conflicts
    ADD CONSTRAINT budget_conflicts_decided_by_fkey FOREIGN KEY (decided_by) REFERENCES public.users(id);


--
-- Name: budget_conflicts budget_conflicts_meeting_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.budget_conflicts
    ADD CONSTRAINT budget_conflicts_meeting_id_fkey FOREIGN KEY (meeting_id) REFERENCES public.meetings(id) ON DELETE CASCADE;


--
-- Name: email_inboxes email_inboxes_email_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_inboxes
    ADD CONSTRAINT email_inboxes_email_id_fkey FOREIGN KEY (email_id) REFERENCES public.emails(id) ON DELETE CASCADE;


--
-- Name: email_inboxes email_inboxes_inbox_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_inboxes
    ADD CONSTRAINT email_inboxes_inbox_id_fkey FOREIGN KEY (inbox_id) REFERENCES public.inboxes(id) ON DELETE CASCADE;


--
-- Name: emails emails_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails
    ADD CONSTRAINT emails_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: emails emails_lead_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails
    ADD CONSTRAINT emails_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES public.leads(id) ON DELETE SET NULL;


--
-- Name: estimates estimates_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estimates
    ADD CONSTRAINT estimates_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: estimates estimates_correction_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estimates
    ADD CONSTRAINT estimates_correction_id_fkey FOREIGN KEY (correction_id) REFERENCES public.ai_corrections(id) ON DELETE SET NULL;


--
-- Name: follow_up_settings follow_up_settings_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.follow_up_settings
    ADD CONSTRAINT follow_up_settings_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: follow_up_templates follow_up_templates_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.follow_up_templates
    ADD CONSTRAINT follow_up_templates_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: follow_ups follow_ups_lead_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.follow_ups
    ADD CONSTRAINT follow_ups_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES public.leads(id) ON DELETE CASCADE;


--
-- Name: google_sheets google_sheets_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.google_sheets
    ADD CONSTRAINT google_sheets_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: inboxes inboxes_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inboxes
    ADD CONSTRAINT inboxes_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: integrations integrations_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.integrations
    ADD CONSTRAINT integrations_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: invitations invitations_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT invitations_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: invitations invitations_invited_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT invitations_invited_by_fkey FOREIGN KEY (invited_by) REFERENCES public.users(id);


--
-- Name: invoices invoices_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invoices
    ADD CONSTRAINT invoices_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: leads leads_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.leads
    ADD CONSTRAINT leads_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: lessons lessons_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lessons
    ADD CONSTRAINT lessons_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: lessons lessons_correction_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lessons
    ADD CONSTRAINT lessons_correction_id_fkey FOREIGN KEY (correction_id) REFERENCES public.ai_corrections(id) ON DELETE SET NULL;


--
-- Name: lessons lessons_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lessons
    ADD CONSTRAINT lessons_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: meeting_points meeting_points_meeting_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.meeting_points
    ADD CONSTRAINT meeting_points_meeting_id_fkey FOREIGN KEY (meeting_id) REFERENCES public.meetings(id) ON DELETE CASCADE;


--
-- Name: meeting_points meeting_points_transcript_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.meeting_points
    ADD CONSTRAINT meeting_points_transcript_id_fkey FOREIGN KEY (transcript_id) REFERENCES public.transcripts(id) ON DELETE SET NULL;


--
-- Name: meetings meetings_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.meetings
    ADD CONSTRAINT meetings_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: meetings meetings_lead_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.meetings
    ADD CONSTRAINT meetings_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES public.leads(id) ON DELETE SET NULL;


--
-- Name: price_rules price_rules_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.price_rules
    ADD CONSTRAINT price_rules_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: review_requests review_requests_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.review_requests
    ADD CONSTRAINT review_requests_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: scope_of_work scope_of_work_edited_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.scope_of_work
    ADD CONSTRAINT scope_of_work_edited_by_fkey FOREIGN KEY (edited_by) REFERENCES public.users(id);


--
-- Name: scope_of_work scope_of_work_lead_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.scope_of_work
    ADD CONSTRAINT scope_of_work_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES public.leads(id) ON DELETE CASCADE;


--
-- Name: scope_of_work scope_of_work_meeting_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.scope_of_work
    ADD CONSTRAINT scope_of_work_meeting_id_fkey FOREIGN KEY (meeting_id) REFERENCES public.meetings(id) ON DELETE SET NULL;


--
-- Name: script_library script_library_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.script_library
    ADD CONSTRAINT script_library_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: sheet_access sheet_access_sheet_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sheet_access
    ADD CONSTRAINT sheet_access_sheet_id_fkey FOREIGN KEY (sheet_id) REFERENCES public.google_sheets(id) ON DELETE CASCADE;


--
-- Name: sheet_access sheet_access_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sheet_access
    ADD CONSTRAINT sheet_access_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: transcripts transcripts_meeting_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.transcripts
    ADD CONSTRAINT transcripts_meeting_id_fkey FOREIGN KEY (meeting_id) REFERENCES public.meetings(id) ON DELETE CASCADE;


--
-- Name: user_inboxes user_inboxes_inbox_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_inboxes
    ADD CONSTRAINT user_inboxes_inbox_id_fkey FOREIGN KEY (inbox_id) REFERENCES public.inboxes(id) ON DELETE CASCADE;


--
-- Name: user_inboxes user_inboxes_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_inboxes
    ADD CONSTRAINT user_inboxes_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: users users_agency_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_agency_id_fkey FOREIGN KEY (agency_id) REFERENCES public.agencies(id) ON DELETE CASCADE;


--
-- Name: users users_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_id_fkey FOREIGN KEY (id) REFERENCES auth.users(id) ON DELETE CASCADE;


--
-- Name: agencies; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.agencies ENABLE ROW LEVEL SECURITY;

--
-- Name: ai_calls agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.ai_calls USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: ai_corrections agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.ai_corrections USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: approvals agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.approvals USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: audit_logs agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.audit_logs USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: emails agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.emails USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: estimates agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.estimates USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: follow_up_settings agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.follow_up_settings USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: follow_up_templates agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.follow_up_templates USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: google_sheets agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.google_sheets USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: inboxes agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.inboxes USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: invitations agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.invitations USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: invoices agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.invoices USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: leads agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.leads USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: lessons agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.lessons USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: meetings agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.meetings USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: price_rules agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.price_rules USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: review_requests agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.review_requests USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: script_library agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.script_library USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: users agency_isolation; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_isolation ON public.users USING ((agency_id = public.current_agency_id())) WITH CHECK ((agency_id = public.current_agency_id()));


--
-- Name: agencies agency_row; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_row ON public.agencies USING ((id = public.current_agency_id())) WITH CHECK ((id = public.current_agency_id()));


--
-- Name: email_inboxes agency_via_email; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_via_email ON public.email_inboxes USING ((EXISTS ( SELECT 1
   FROM public.emails e
  WHERE ((e.id = email_inboxes.email_id) AND (e.agency_id = public.current_agency_id()))))) WITH CHECK ((EXISTS ( SELECT 1
   FROM public.emails e
  WHERE ((e.id = email_inboxes.email_id) AND (e.agency_id = public.current_agency_id())))));


--
-- Name: user_inboxes agency_via_inbox; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_via_inbox ON public.user_inboxes USING ((EXISTS ( SELECT 1
   FROM public.inboxes i
  WHERE ((i.id = user_inboxes.inbox_id) AND (i.agency_id = public.current_agency_id()))))) WITH CHECK ((EXISTS ( SELECT 1
   FROM public.inboxes i
  WHERE ((i.id = user_inboxes.inbox_id) AND (i.agency_id = public.current_agency_id())))));


--
-- Name: follow_ups agency_via_lead; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_via_lead ON public.follow_ups USING ((EXISTS ( SELECT 1
   FROM public.leads l
  WHERE ((l.id = follow_ups.lead_id) AND (l.agency_id = public.current_agency_id()))))) WITH CHECK ((EXISTS ( SELECT 1
   FROM public.leads l
  WHERE ((l.id = follow_ups.lead_id) AND (l.agency_id = public.current_agency_id())))));


--
-- Name: scope_of_work agency_via_lead; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_via_lead ON public.scope_of_work USING ((EXISTS ( SELECT 1
   FROM public.leads l
  WHERE ((l.id = scope_of_work.lead_id) AND (l.agency_id = public.current_agency_id()))))) WITH CHECK ((EXISTS ( SELECT 1
   FROM public.leads l
  WHERE ((l.id = scope_of_work.lead_id) AND (l.agency_id = public.current_agency_id())))));


--
-- Name: budget_conflicts agency_via_meeting; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_via_meeting ON public.budget_conflicts USING ((EXISTS ( SELECT 1
   FROM public.meetings m
  WHERE ((m.id = budget_conflicts.meeting_id) AND (m.agency_id = public.current_agency_id()))))) WITH CHECK ((EXISTS ( SELECT 1
   FROM public.meetings m
  WHERE ((m.id = budget_conflicts.meeting_id) AND (m.agency_id = public.current_agency_id())))));


--
-- Name: meeting_points agency_via_meeting; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_via_meeting ON public.meeting_points USING ((EXISTS ( SELECT 1
   FROM public.meetings m
  WHERE ((m.id = meeting_points.meeting_id) AND (m.agency_id = public.current_agency_id()))))) WITH CHECK ((EXISTS ( SELECT 1
   FROM public.meetings m
  WHERE ((m.id = meeting_points.meeting_id) AND (m.agency_id = public.current_agency_id())))));


--
-- Name: transcripts agency_via_meeting; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_via_meeting ON public.transcripts USING ((EXISTS ( SELECT 1
   FROM public.meetings m
  WHERE ((m.id = transcripts.meeting_id) AND (m.agency_id = public.current_agency_id()))))) WITH CHECK ((EXISTS ( SELECT 1
   FROM public.meetings m
  WHERE ((m.id = transcripts.meeting_id) AND (m.agency_id = public.current_agency_id())))));


--
-- Name: sheet_access agency_via_sheet; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY agency_via_sheet ON public.sheet_access USING ((EXISTS ( SELECT 1
   FROM public.google_sheets s
  WHERE ((s.id = sheet_access.sheet_id) AND (s.agency_id = public.current_agency_id()))))) WITH CHECK ((EXISTS ( SELECT 1
   FROM public.google_sheets s
  WHERE ((s.id = sheet_access.sheet_id) AND (s.agency_id = public.current_agency_id())))));


--
-- Name: ai_calls; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.ai_calls ENABLE ROW LEVEL SECURITY;

--
-- Name: ai_corrections; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.ai_corrections ENABLE ROW LEVEL SECURITY;

--
-- Name: approvals; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.approvals ENABLE ROW LEVEL SECURITY;

--
-- Name: audit_logs; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

--
-- Name: budget_conflicts; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.budget_conflicts ENABLE ROW LEVEL SECURITY;

--
-- Name: email_inboxes; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.email_inboxes ENABLE ROW LEVEL SECURITY;

--
-- Name: emails; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.emails ENABLE ROW LEVEL SECURITY;

--
-- Name: estimates; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.estimates ENABLE ROW LEVEL SECURITY;

--
-- Name: follow_up_settings; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.follow_up_settings ENABLE ROW LEVEL SECURITY;

--
-- Name: follow_up_templates; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.follow_up_templates ENABLE ROW LEVEL SECURITY;

--
-- Name: follow_ups; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.follow_ups ENABLE ROW LEVEL SECURITY;

--
-- Name: google_sheets; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.google_sheets ENABLE ROW LEVEL SECURITY;

--
-- Name: inboxes; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.inboxes ENABLE ROW LEVEL SECURITY;

--
-- Name: integrations; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.integrations ENABLE ROW LEVEL SECURITY;

--
-- Name: invitations; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.invitations ENABLE ROW LEVEL SECURITY;

--
-- Name: invoices; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.invoices ENABLE ROW LEVEL SECURITY;

--
-- Name: leads; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.leads ENABLE ROW LEVEL SECURITY;

--
-- Name: lessons; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.lessons ENABLE ROW LEVEL SECURITY;

--
-- Name: meeting_points; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.meeting_points ENABLE ROW LEVEL SECURITY;

--
-- Name: meetings; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.meetings ENABLE ROW LEVEL SECURITY;

--
-- Name: integrations own_integrations; Type: POLICY; Schema: public; Owner: -
--

CREATE POLICY own_integrations ON public.integrations USING ((user_id = auth.uid())) WITH CHECK ((user_id = auth.uid()));


--
-- Name: price_rules; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.price_rules ENABLE ROW LEVEL SECURITY;

--
-- Name: review_requests; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.review_requests ENABLE ROW LEVEL SECURITY;

--
-- Name: scope_of_work; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.scope_of_work ENABLE ROW LEVEL SECURITY;

--
-- Name: script_library; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.script_library ENABLE ROW LEVEL SECURITY;

--
-- Name: sheet_access; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.sheet_access ENABLE ROW LEVEL SECURITY;

--
-- Name: transcripts; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.transcripts ENABLE ROW LEVEL SECURITY;

--
-- Name: user_inboxes; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.user_inboxes ENABLE ROW LEVEL SECURITY;

--
-- Name: users; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;

--
-- PostgreSQL database dump complete
--

\unrestrict DWeGr3KBzu1tSpW9acWhSIJN82yxzUIz4IjRm6s4UYrBBJB17j0XDe0D43gnkDt

