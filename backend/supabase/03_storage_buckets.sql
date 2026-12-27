-- ==========================================================================
-- FirstGear Driving School — Private Supabase Storage Bucket Setup
-- Creates a non-public bucket for learner ID proof, address proof, photos,
-- and licence documents. Access strictly via FastAPI signed URLs only.
-- ==========================================================================

INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'firstgear-private-docs',
    'firstgear-private-docs',
    false,
    5242880, -- 5 MB max per upload
    ARRAY['application/pdf', 'image/jpeg', 'image/png', 'image/webp']
)
ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

-- Ensure zero public read/write policies exist on this private bucket.
-- FastAPI uses the server-side SUPABASE_SERVICE_ROLE_KEY (never exposed to browser)
-- to upload files and generate short-lived signed download URLs after RBAC checks.
