ALTER TABLE public.invoices DROP CONSTRAINT IF EXISTS invoices_payment_status_check;
ALTER TABLE public.invoices ADD CONSTRAINT invoices_payment_status_check CHECK (payment_status IN ('pending', 'unpaid', 'paid', 'void'));
ALTER TABLE public.invoices ALTER COLUMN invoice_id DROP NOT NULL;
ALTER TABLE public.invoices ADD COLUMN IF NOT EXISTS customer_email text;
ALTER TABLE public.invoices ADD COLUMN IF NOT EXISTS stripe_customer_id text;
ALTER TABLE public.invoices ADD COLUMN IF NOT EXISTS created_at timestamp with time zone NOT NULL DEFAULT now();
CREATE INDEX IF NOT EXISTS invoices_agency_customer_email_idx ON public.invoices (agency_id, lower(customer_email));
