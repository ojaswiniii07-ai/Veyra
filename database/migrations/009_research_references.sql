-- ============================================================
-- Veyra · 009_research_references.sql
-- Research papers and case study ↔ paper associations
-- ============================================================
-- Depends on: 008_case_studies.sql (ai_case_studies)
-- ============================================================

BEGIN;

-- ============================================================
-- research_papers
-- ============================================================
-- Catalogue of external research literature that case studies
-- can cite. DOI is unique where present (NULL for preprints
-- or non-DOI sources). Authors are stored as a native
-- PostgreSQL TEXT array for containment and GIN-index queries.

CREATE TABLE research_papers (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    title               VARCHAR(500)    NOT NULL,
    authors             TEXT[]          NOT NULL,
    doi                 VARCHAR(100),
    publication_year    SMALLINT,
    journal             VARCHAR(255),
    source_url          VARCHAR(1000),
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT now(),

    CONSTRAINT uq_research_papers_doi UNIQUE (doi)
);

COMMENT ON TABLE  research_papers       IS 'External research literature catalogue for case study citations.';
COMMENT ON COLUMN research_papers.authors IS 'PostgreSQL TEXT array, e.g. {"Rajpurkar P", "Irvin J", "Lungren M"}. Supports GIN indexing.';
COMMENT ON COLUMN research_papers.doi   IS 'Digital Object Identifier. NULL for preprints or non-DOI sources.';

CREATE TRIGGER trg_research_papers_updated_at
    BEFORE UPDATE ON research_papers
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================
-- case_study_papers  (many-to-many junction)
-- ============================================================
-- A case study can cite multiple papers;
-- a paper can be cited by multiple case studies.
--
-- CASCADE on case_study_id: deleting a case study removes
-- its citation links.
-- RESTRICT on paper_id: a paper that is still cited cannot
-- be deleted without first removing the citations.

CREATE TABLE case_study_papers (
    case_study_id   UUID    NOT NULL REFERENCES ai_case_studies(id) ON DELETE CASCADE,
    paper_id        UUID    NOT NULL REFERENCES research_papers(id) ON DELETE RESTRICT,

    PRIMARY KEY (case_study_id, paper_id)
);

COMMENT ON TABLE case_study_papers IS 'Junction: ai_case_studies ↔ research_papers (many-to-many).';

COMMIT;
