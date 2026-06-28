-- =============================================================================
-- Herbicide Product Intelligence Database (HPID) – PostgreSQL Schema
-- Supabase-compatible (UUID primary keys, RLS-ready)
-- =============================================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";       -- trigram search
CREATE EXTENSION IF NOT EXISTS "unaccent";       -- accent-insensitive search

-- =============================================================================
-- COMPANIES
-- =============================================================================

CREATE TABLE IF NOT EXISTS companies (
    company_id      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_name    TEXT NOT NULL,
    short_name      TEXT,                        -- e.g. "bayer", used in file paths
    website         TEXT,
    country         TEXT NOT NULL DEFAULT 'US',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_companies_short_name ON companies (lower(short_name));
CREATE INDEX IF NOT EXISTS ix_companies_name ON companies USING gin (company_name gin_trgm_ops);

-- =============================================================================
-- ACTIVE INGREDIENTS
-- =============================================================================

CREATE TABLE IF NOT EXISTS active_ingredients (
    ingredient_id   UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ingredient_name TEXT NOT NULL,
    cas_number      TEXT,
    iupac_name      TEXT,
    hrac_group      TEXT,   -- current HRAC 2020 code, e.g. "A", "B", "C1"
    wssa_group      INTEGER,
    mode_of_action  TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_active_ingredients_name
    ON active_ingredients (lower(ingredient_name));
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_ingredients_cas
    ON active_ingredients (cas_number) WHERE cas_number IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_active_ingredients_hrac
    ON active_ingredients (hrac_group);

-- =============================================================================
-- CROPS
-- =============================================================================

CREATE TABLE IF NOT EXISTS crops (
    crop_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_name       TEXT NOT NULL,              -- common name, lowercase normalized
    scientific_name TEXT,
    usda_symbol     TEXT,                       -- USDA PLANTS symbol
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_crops_name ON crops (lower(crop_name));
CREATE INDEX IF NOT EXISTS ix_crops_name_trgm ON crops USING gin (crop_name gin_trgm_ops);

-- =============================================================================
-- WEEDS
-- =============================================================================

CREATE TABLE IF NOT EXISTS weeds (
    weed_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    common_name     TEXT NOT NULL,
    scientific_name TEXT,
    accepted_name   TEXT,                       -- accepted taxonomic name (GBIF/WFO)
    gbif_taxon_key  BIGINT,
    usda_symbol     TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_weeds_common  ON weeds USING gin (common_name  gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_weeds_sci     ON weeds USING gin (scientific_name gin_trgm_ops);

CREATE TABLE IF NOT EXISTS weed_synonyms (
    synonym_id      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    weed_id         UUID NOT NULL REFERENCES weeds (weed_id) ON DELETE CASCADE,
    synonym_text    TEXT NOT NULL,
    synonym_type    TEXT NOT NULL DEFAULT 'common',  -- common | scientific | trade
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_weed_synonyms_weed ON weed_synonyms (weed_id);

-- =============================================================================
-- HERBICIDE PRODUCTS
-- =============================================================================

CREATE TABLE IF NOT EXISTS herbicides (
    product_id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_id              UUID NOT NULL REFERENCES companies (company_id),
    product_name            TEXT NOT NULL,
    brand_name              TEXT,               -- alternative trade name
    epa_registration_number TEXT,              -- e.g. "264-1012"
    formulation_name        TEXT,               -- e.g. "Liberty Ultra Herbicide"
    formulation_type        TEXT,               -- SC, EC, DF, WG, WDG, SG, SL, ME, OD, EW, ULV
    signal_word             TEXT,               -- CAUTION | WARNING | DANGER
    use_classification      TEXT,               -- general_use | restricted_use
    product_url             TEXT,               -- canonical product page
    is_active               BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_confirmed_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_herbicides_company
    ON herbicides (company_id);
CREATE INDEX IF NOT EXISTS ix_herbicides_name_trgm
    ON herbicides USING gin (product_name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_herbicides_epa
    ON herbicides (epa_registration_number) WHERE epa_registration_number IS NOT NULL;

-- =============================================================================
-- HERBICIDE ↔ ACTIVE INGREDIENTS
-- =============================================================================

CREATE TABLE IF NOT EXISTS herbicide_active_ingredients (
    product_id      UUID NOT NULL REFERENCES herbicides (product_id) ON DELETE CASCADE,
    ingredient_id   UUID NOT NULL REFERENCES active_ingredients (ingredient_id),
    concentration   NUMERIC(10,4),
    units           TEXT NOT NULL DEFAULT '%',  -- %, g/L, lb/gal, etc.
    PRIMARY KEY (product_id, ingredient_id)
);

CREATE INDEX IF NOT EXISTS ix_hai_ingredient ON herbicide_active_ingredients (ingredient_id);

-- =============================================================================
-- HERBICIDE MODES OF ACTION (redundant join, kept for fast HRAC queries)
-- =============================================================================

CREATE TABLE IF NOT EXISTS herbicide_modes_of_action (
    product_id      UUID NOT NULL REFERENCES herbicides (product_id) ON DELETE CASCADE,
    hrac_group      TEXT NOT NULL,
    wssa_group      INTEGER,
    mode_of_action  TEXT,
    PRIMARY KEY (product_id, hrac_group)
);

CREATE INDEX IF NOT EXISTS ix_hmoa_hrac ON herbicide_modes_of_action (hrac_group);

-- =============================================================================
-- HERBICIDE ↔ CROPS
-- =============================================================================

CREATE TABLE IF NOT EXISTS herbicide_crops (
    product_id  UUID NOT NULL REFERENCES herbicides (product_id) ON DELETE CASCADE,
    crop_id     UUID NOT NULL REFERENCES crops (crop_id),
    PRIMARY KEY (product_id, crop_id)
);

CREATE INDEX IF NOT EXISTS ix_hcrops_crop ON herbicide_crops (crop_id);

-- =============================================================================
-- HERBICIDE ↔ WEEDS
-- =============================================================================

CREATE TABLE IF NOT EXISTS herbicide_weeds (
    product_id  UUID NOT NULL REFERENCES herbicides (product_id) ON DELETE CASCADE,
    weed_id     UUID NOT NULL REFERENCES weeds (weed_id),
    control_type TEXT NOT NULL DEFAULT 'control',  -- control | suppression | partial
    PRIMARY KEY (product_id, weed_id)
);

CREATE INDEX IF NOT EXISTS ix_hweeds_weed ON herbicide_weeds (weed_id);

-- =============================================================================
-- USE RATES
-- =============================================================================

CREATE TABLE IF NOT EXISTS use_rates (
    rate_id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    product_id          UUID NOT NULL REFERENCES herbicides (product_id) ON DELETE CASCADE,
    crop_id             UUID REFERENCES crops (crop_id),
    weed_id             UUID REFERENCES weeds (weed_id),
    minimum_rate        NUMERIC(10,4),
    maximum_rate        NUMERIC(10,4),
    units               TEXT NOT NULL DEFAULT 'fl oz/acre',
    application_timing  TEXT,   -- preplant | preemergence | postemergence | burndown | harvest_aid | desiccation
    carrier_volume_min  NUMERIC(8,2),
    carrier_volume_max  NUMERIC(8,2),
    carrier_units       TEXT DEFAULT 'GPA',
    adjuvant_notes      TEXT,
    notes               TEXT
);

CREATE INDEX IF NOT EXISTS ix_use_rates_product ON use_rates (product_id);
CREATE INDEX IF NOT EXISTS ix_use_rates_crop    ON use_rates (crop_id);
CREATE INDEX IF NOT EXISTS ix_use_rates_weed    ON use_rates (weed_id);

-- =============================================================================
-- RESTRICTIONS
-- =============================================================================

CREATE TABLE IF NOT EXISTS restrictions (
    restriction_id   UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    product_id       UUID NOT NULL REFERENCES herbicides (product_id) ON DELETE CASCADE,
    restriction_type TEXT NOT NULL,   -- PHI | REI | grazing | rotational_crop | temperature | wind | rainfastness
    crop_id          UUID REFERENCES crops (crop_id),
    restriction_text TEXT NOT NULL,
    value_numeric    NUMERIC(10,2),
    value_units      TEXT            -- days, hours, °F, mph, etc.
);

CREATE INDEX IF NOT EXISTS ix_restrictions_product ON restrictions (product_id);
CREATE INDEX IF NOT EXISTS ix_restrictions_type    ON restrictions (restriction_type);

-- =============================================================================
-- DOCUMENTS
-- =============================================================================

CREATE TABLE IF NOT EXISTS documents (
    document_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    product_id          UUID NOT NULL REFERENCES herbicides (product_id) ON DELETE CASCADE,
    document_type       TEXT NOT NULL,
        -- federal_label | state_label | supplemental_label | sln_label |
        -- sds | technical_bulletin | product_guide | crop_guide |
        -- tank_mix_guide | stewardship | resistance_management
    document_title      TEXT,
    state_code          TEXT,               -- two-letter state for state labels
    publication_date    DATE,
    revision_date       DATE,
    pdf_url             TEXT,               -- canonical source URL
    local_storage_path  TEXT,               -- relative to LOCAL_DOCUMENTS_ROOT
    s3_key              TEXT,               -- key in object storage
    checksum_sha256     TEXT,               -- SHA-256 of raw PDF bytes
    checksum_xxhash     TEXT,               -- fast xxHash for dedup
    file_size_bytes     BIGINT,
    is_superseded       BOOLEAN NOT NULL DEFAULT FALSE,
    superseded_by       UUID REFERENCES documents (document_id),
    extracted_at        TIMESTAMPTZ,
    extraction_status   TEXT NOT NULL DEFAULT 'pending',
        -- pending | processing | completed | failed | skipped
    extraction_error    TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_documents_product   ON documents (product_id);
CREATE INDEX IF NOT EXISTS ix_documents_type      ON documents (document_type);
CREATE INDEX IF NOT EXISTS ix_documents_checksum  ON documents (checksum_sha256) WHERE checksum_sha256 IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_documents_state     ON documents (state_code) WHERE state_code IS NOT NULL;

-- =============================================================================
-- CRAWL RUNS (audit trail)
-- =============================================================================

CREATE TABLE IF NOT EXISTS crawl_runs (
    run_id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_id      UUID REFERENCES companies (company_id),
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at     TIMESTAMPTZ,
    status          TEXT NOT NULL DEFAULT 'running',  -- running | completed | failed
    pages_crawled   INTEGER NOT NULL DEFAULT 0,
    pdfs_found      INTEGER NOT NULL DEFAULT 0,
    pdfs_new        INTEGER NOT NULL DEFAULT 0,
    pdfs_updated    INTEGER NOT NULL DEFAULT 0,
    error_message   TEXT
);

-- =============================================================================
-- EXTRACTION JOBS (track AI pipeline progress)
-- =============================================================================

CREATE TABLE IF NOT EXISTS extraction_jobs (
    job_id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id     UUID NOT NULL REFERENCES documents (document_id) ON DELETE CASCADE,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at     TIMESTAMPTZ,
    status          TEXT NOT NULL DEFAULT 'pending',
    ai_model        TEXT,
    prompt_tokens   INTEGER,
    output_tokens   INTEGER,
    raw_json        JSONB,
    error_message   TEXT
);

CREATE INDEX IF NOT EXISTS ix_extraction_jobs_doc    ON extraction_jobs (document_id);
CREATE INDEX IF NOT EXISTS ix_extraction_jobs_status ON extraction_jobs (status);

-- =============================================================================
-- EMBEDDINGS (for RAG / WeedChat)
-- =============================================================================

CREATE TABLE IF NOT EXISTS product_embeddings (
    embedding_id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    product_id      UUID NOT NULL REFERENCES herbicides (product_id) ON DELETE CASCADE,
    chunk_text      TEXT NOT NULL,
    embedding       VECTOR(768),         -- requires pgvector extension
    model_name      TEXT NOT NULL DEFAULT 'text-embedding-004',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =============================================================================
-- HELPER FUNCTIONS & TRIGGERS
-- =============================================================================

CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['companies', 'active_ingredients', 'herbicides', 'documents']
    LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%s_updated_at
             BEFORE UPDATE ON %s
             FOR EACH ROW EXECUTE FUNCTION update_updated_at()',
            t, t
        );
    END LOOP;
END;
$$;

-- =============================================================================
-- SEED: COMPANIES
-- =============================================================================

INSERT INTO companies (company_name, short_name, website, country) VALUES
    ('Bayer Crop Science',          'bayer',        'https://www.cropscience.bayer.us',              'US'),
    ('Syngenta Crop Protection',    'syngenta',     'https://www.syngenta-us.com',                   'US'),
    ('Corteva Agriscience',         'corteva',      'https://www.corteva.us',                        'US'),
    ('BASF Agricultural Solutions', 'basf',         'https://agriculture.basf.us',                   'US'),
    ('FMC Agricultural Solutions',  'fmc',          'https://www.fmc.com/en/agriculture-solutions',  'US'),
    ('Valent USA',                  'valent',       'https://www.valent.com',                        'US'),
    ('UPL North America',           'upl',          'https://www.upl-ltd.com/us',                    'US'),
    ('Nufarm Americas',             'nufarm',       'https://www.nufarm.com/us',                     'US'),
    ('Albaugh',                     'albaugh',      'https://www.albaugh.com',                       'US'),
    ('ADAMA',                       'adama',        'https://www.adama.com',                         'US'),
    ('Summit Agro',                 'summitagro',   'https://www.summitagro-usa.com',                'US'),
    ('Atticus LLC',                 'atticus',      'https://atticusllc.com',                        'US'),
    ('Gowan',                       'gowan',        'https://www.gowanco.com',                       'US'),
    ('Helena Agri-Enterprises',     'helena',       'https://www.helenaagri.com',                    'US'),
    ('Drexel Chemical',             'drexel',       'https://www.drexchem.com',                      'US'),
    ('WinField United',             'winfield',     'https://www.winfieldunited.com',                'US'),
    ('Tenkoz',                      'tenkoz',       'https://www.tenkoz.com',                        'US'),
    ('Sipcam Agro USA',             'sipcam',       'https://www.sipcamagrousa.com',                 'US'),
    ('AMVAC Chemical Corporation',  'amvac',        'https://www.amvac.com',                         'US'),
    ('Loveland Products',           'loveland',     'https://www.lovelandproducts.com',              'US')
ON CONFLICT DO NOTHING;

-- =============================================================================
-- SEED: WELL-KNOWN ACTIVE INGREDIENTS
-- =============================================================================

INSERT INTO active_ingredients (ingredient_name, cas_number, hrac_group, wssa_group, mode_of_action) VALUES
    ('glyphosate',          '1071-83-6',    'G',    9,  'EPSP synthase inhibitor'),
    ('glufosinate-ammonium','77182-82-2',   'H',    10, 'Glutamine synthetase inhibitor'),
    ('2,4-D',               '94-75-7',     'O',    4,  'Synthetic auxin'),
    ('dicamba',             '1918-00-9',   'O',    4,  'Synthetic auxin'),
    ('atrazine',            '1912-24-9',   'C1',   5,  'PS II inhibitor'),
    ('mesotrione',          '104206-82-8', 'F2',   27, 'HPPD inhibitor'),
    ('acetochlor',          '34256-82-1',  'K3',   15, 'VLCFA inhibitor'),
    ('metolachlor',         '51218-45-2',  'K3',   15, 'VLCFA inhibitor'),
    ('S-metolachlor',       '87392-12-9',  'K3',   15, 'VLCFA inhibitor'),
    ('chlorimuron-ethyl',   '90982-32-4',  'B',    2,  'ALS inhibitor'),
    ('flumioxazin',         '103361-09-7', 'E',    14, 'PPO inhibitor'),
    ('saflufenacil',        '372137-35-4', 'E',    14, 'PPO inhibitor'),
    ('imazethapyr',         '81335-77-5',  'B',    2,  'ALS inhibitor'),
    ('pendimethalin',       '40487-42-1',  'K1',   3,  'Tubulin polymerization inhibitor'),
    ('trifluralin',         '1582-09-8',   'K1',   3,  'Tubulin polymerization inhibitor'),
    ('paraquat',            '4685-14-7',   'D',    22, 'PS I electron diverter'),
    ('linuron',             '330-55-2',    'C2',   7,  'PS II inhibitor'),
    ('clethodim',           '99129-21-2',  'A',    1,  'ACCase inhibitor'),
    ('sethoxydim',          '74051-80-2',  'A',    1,  'ACCase inhibitor'),
    ('quizalofop-p-ethyl',  '100646-51-3', 'A',    1,  'ACCase inhibitor'),
    ('florpyrauxifen-benzyl','1390661-72-9','O',   4,  'Synthetic auxin'),
    ('halauxifen-methyl',   '943831-98-9', 'O',    4,  'Synthetic auxin'),
    ('aminopyralid',        '150114-71-9', 'O',    4,  'Synthetic auxin'),
    ('fluroxypyr',          '69377-81-7',  'O',    4,  'Synthetic auxin'),
    ('isoxaflutole',        '141112-29-0', 'F2',   27, 'HPPD inhibitor'),
    ('tembotrione',         '335104-84-2', 'F2',   27, 'HPPD inhibitor'),
    ('topramezone',         '210631-68-8', 'F2',   27, 'HPPD inhibitor'),
    ('thifensulfuron-methyl','79277-27-3', 'B',    2,  'ALS inhibitor'),
    ('tribenuron-methyl',   '101200-48-0', 'B',    2,  'ALS inhibitor'),
    ('pyroxasulfone',       '447399-55-5', 'K3',   15, 'VLCFA inhibitor'),
    ('indaziflam',          '950782-86-2', 'L',    29, 'Cellulose biosynthesis inhibitor')
ON CONFLICT (lower(ingredient_name)) DO NOTHING;

COMMENT ON TABLE companies IS 'Crop protection manufacturers and registrants';
COMMENT ON TABLE herbicides IS 'Individual herbicide product registrations';
COMMENT ON TABLE active_ingredients IS 'Herbicide active ingredient reference table';
COMMENT ON TABLE documents IS 'All downloaded label PDFs and associated documents';
COMMENT ON TABLE use_rates IS 'Application rates per product/crop/weed combination';
COMMENT ON TABLE restrictions IS 'PHI, REI, rotational, and other use restrictions';
COMMENT ON TABLE extraction_jobs IS 'AI extraction pipeline job audit trail';
