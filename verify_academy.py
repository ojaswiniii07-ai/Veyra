"""
Veyra Platform - Veyra Academy Case Studies Verification Suite
Tests all 17 case study requirements:
1. Unique case study ID
2. Associated X-ray image IDs (many-to-many junction)
3. Anatomical region
4. Suspected fracture category (with normal vs fracture-positive)
5. AI-generated case description
6. Radiographic observations
7. Relevant clinical context (de-identified)
8. Anatomical explanation
9. General treatment education
10. Possible complications
11. Recovery and rehabilitation information
12. Supporting medical research papers (many-to-many relationship)
13. AI model version used
14. Case generation timestamp
15. Expert review status
16. Reviewer comments and corrections
17. Publication status & lifecycle

Also tests:
- Strict separation of AI-generated content from expert-reviewed content
- Automatic draft synthesis from AI analysis
- Revision history audit trail
- Veyra Academy multi-attribute search
- Access controls (hiding drafts from students)
- Mandatory educational disclaimer (never a personal diagnosis)
- Prevention of identifiable patient information exposure
"""
import sys
import os
import uuid
from datetime import datetime, timezone
from fastapi import HTTPException

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.enums import (
    UserRole,
    AccountStatus,
    ReviewStatus,
    PublicationStatus,
    ImageCategory,
    ImageSource,
    ImageFormat,
    VerificationStatus,
    ProcessingStatus,
)
from app.models.user import User
from app.models.xray import Xray
from app.models.ai_analysis import AIAnalysis
from app.models.case_study import AICaseStudy, CaseStudyXray, CaseStudyPaper, CaseStudyRevision
from app.models.paper import ResearchPaper

from app.services.auth import CurrentUser
from app.schemas.case_study import (
    CaseStudyGenerateRequest,
    CaseStudyReviewRequest,
    CaseStudyPublishRequest,
    CaseStudyLinkXrayRequest,
    CaseStudyLinkPaperRequest,
    ResearchPaperCreate,
)
from app.routers.case_study import (
    generate_draft_case,
    list_cases,
    get_case_study,
    review_case,
    publish_case,
    link_xray,
    link_paper,
    create_paper_endpoint,
    list_papers_endpoint,
    get_case_revisions,
)

def run_academy_verification():
    print("\n" + "="*80, flush=True)
    print(" VEYRA ACADEMY - AI-GENERATED ORTHOPAEDIC CASE STUDY SYSTEM VERIFICATION", flush=True)
    print("="*80, flush=True)

    # 1. Initialize in-memory test database
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    # 2. Define user personas
    doctor_reviewer = CurrentUser(
        id=uuid.UUID("b0000000-0000-0000-0000-000000000001"),
        name="Dr. Sarah Chen, MD (Orthopaedic Specialist)",
        email="dr.chen@veyra-academy.org",
        role=UserRole.DOCTOR
    )
    researcher_user = CurrentUser(
        id=uuid.UUID("b0000000-0000-0000-0000-000000000002"),
        name="Dr. Alan Turing (Bio-imaging Researcher)",
        email="a.turing@veyra-research.org",
        role=UserRole.RESEARCHER
    )
    student_user = CurrentUser(
        id=uuid.UUID("b0000000-0000-0000-0000-000000000003"),
        name="Alex Mercer (Medical Student)",
        email="alex.m@medschool.edu",
        role=UserRole.MEDICAL_STUDENT
    )
    admin_user = CurrentUser(
        id=uuid.UUID("b0000000-0000-0000-0000-000000000009"),
        name="System Administrator",
        email="admin@veyra.dev",
        role=UserRole.ADMIN
    )

    # Seed users in DB for foreign key consistency
    for u in [doctor_reviewer, researcher_user, student_user, admin_user]:
        db.add(User(
            id=u.id,
            email=u.email,
            password_hash="mock_hash_for_test",
            name=u.name,
            role=u.role,
            status=AccountStatus.ACTIVE
        ))
    db.commit()

    # 3. Seed X-ray radiographs
    xray_ap = Xray(
        id=uuid.uuid4(),
        category=ImageCategory.RESEARCH,
        source=ImageSource.RESEARCH_DATASET,
        storage_provider="s3",
        storage_bucket="veyra-research-xrays",
        object_key="research/2026/11/xray-wrist-ap.dcm",
        storage_uri="s3://veyra-research-xrays/research/2026/11/xray-wrist-ap.dcm",
        format=ImageFormat.DICOM,
        file_size_bytes=2048576,
        checksum_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        anatomical_region="upper_limb",
        body_part="wrist",
        deidentified=True,
        verification_status=VerificationStatus.VERIFIED,
        image_metadata={"projection_view": "AP", "is_fracture_positive": True, "fracture_type": "distal_radius_fracture"},
        processing_history=[]
    )
    xray_lateral = Xray(
        id=uuid.uuid4(),
        category=ImageCategory.RESEARCH,
        source=ImageSource.RESEARCH_DATASET,
        storage_provider="s3",
        storage_bucket="veyra-research-xrays",
        object_key="research/2026/11/xray-wrist-lateral.dcm",
        storage_uri="s3://veyra-research-xrays/research/2026/11/xray-wrist-lateral.dcm",
        format=ImageFormat.DICOM,
        file_size_bytes=1984210,
        checksum_sha256="a1b2c3d4e5f60718293a4b5c6d7e8f90123456789abcdef0123456789abcdef0",
        anatomical_region="upper_limb",
        body_part="wrist",
        deidentified=True,
        verification_status=VerificationStatus.VERIFIED,
        image_metadata={"projection_view": "Lateral", "is_fracture_positive": True, "fracture_type": "distal_radius_fracture"},
        processing_history=[]
    )
    db.add_all([xray_ap, xray_lateral])
    db.commit()

    # 4. Seed AI analysis run
    ai_run = AIAnalysis(
        id=uuid.uuid4(),
        xray_id=xray_ap.id,
        model_name="veyra-ortho-vision-llm",
        model_version="2.1.0",
        predicted_fracture_class="distal_radius_fracture",
        anatomical_localisation="distal radial metaphysis",
        bounding_boxes=[{"box_2d": [120, 140, 280, 310], "label": "cortical step-off", "confidence": 0.94}],
        findings={"displacement_mm": 3.4, "dorsal_tilt_degrees": 18, "intra_articular_extension": True},
        status=ProcessingStatus.COMPLETED
    )
    db.add(ai_run)
    db.commit()

    print("[+] Test database and seeded radiographs / AI analyses ready.\n")

    # =========================================================================
    # STAGE 1: Automatic Draft Case Study Synthesis
    # =========================================================================
    print("--> STAGE 1: Synthesizing AI-Generated Educational Case Study Draft...")
    draft_request = CaseStudyGenerateRequest(
        xray_id=xray_ap.id,
        analysis_id=ai_run.id,
        custom_title="Distal Radius Intra-articular Shear Fracture with Dorsal Comminution"
    )
    draft_case = generate_draft_case(
        payload=draft_request,
        db=db,
        current_user=doctor_reviewer
    )

    # Verification of Required Fields
    assert draft_case.id is not None, "Requirement 1 Failed: Missing unique Case Study ID"
    assert len(draft_case.associated_xrays) >= 1, "Requirement 2 Failed: Missing associated primary X-ray"
    assert draft_case.associated_xrays[0].xray_id == xray_ap.id
    assert draft_case.associated_xrays[0].is_primary_view is True
    assert draft_case.associated_xrays[0].signed_url is not None, "Primary X-ray signed URL must be present"
    assert draft_case.anatomical_region == "upper_limb", "Requirement 3 Failed: Anatomical region"
    assert draft_case.body_part == "wrist"
    assert draft_case.suspected_fracture_type == "distal_radius_fracture", "Requirement 4 Failed: Fracture category"
    assert draft_case.is_fracture_positive is True, "Requirement 4 Failed: Fracture positive flag"
    
    # AI generated educational sections
    assert draft_case.ai_case_description != "", "Requirement 5 Failed: AI case description"
    assert len(draft_case.ai_radiographic_observations) > 0, "Requirement 6 Failed: AI radiographic observations"
    assert draft_case.ai_clinical_context is not None, "Requirement 7 Failed: Clinical context"
    assert "patient" in draft_case.ai_clinical_context.lower() or "fall" in draft_case.ai_clinical_context.lower()
    assert draft_case.ai_anatomical_explanation != "", "Requirement 8 Failed: Anatomical explanation"
    assert draft_case.ai_treatment_education != "", "Requirement 9 Failed: Treatment education"
    assert len(draft_case.ai_possible_complications) > 0, "Requirement 10 Failed: Possible complications"
    assert draft_case.ai_rehabilitation_info != "", "Requirement 11 Failed: Rehabilitation info"
    
    # Model provenance and generation timestamp
    assert draft_case.model_name == "veyra-ortho-vision-llm", "Requirement 13 Failed: Model name"
    assert draft_case.model_version == "2.1.0", "Requirement 13 Failed: Model version"
    assert draft_case.generated_at is not None, "Requirement 14 Failed: Generation timestamp"

    # Governance & Separation Verification
    assert draft_case.review_status == ReviewStatus.PENDING, "Requirement 15 Failed: Initial status must be pending"
    assert draft_case.is_expert_reviewed is False, "Draft must not be marked expert-reviewed initially"
    assert draft_case.reviewed_case_description is None, "AI content must be strictly separated from reviewed content"
    assert draft_case.publication_status == PublicationStatus.DRAFT, "Requirement 17 Failed: Publication status must be draft"
    
    # Educational Disclaimer Verification
    assert "not constitute a confirmed personal patient diagnosis" in draft_case.disclaimer.lower(), (
        "CRITICAL: Non-diagnostic medical disclaimer must be present!"
    )

    print(f"    [PASSED] Draft case created: ID={draft_case.id}")
    print(f"    [PASSED] Model: {draft_case.model_name} (v{draft_case.model_version})")
    print(f"    [PASSED] Disclaimer verified: '{draft_case.disclaimer[:70]}...'")

    # =========================================================================
    # STAGE 2: Research Literature Catalogue & Many-to-Many Linking
    # =========================================================================
    print("\n--> STAGE 2: Registering Scientific Literature and Linking to Case Study...")
    paper_1_payload = ResearchPaperCreate(
        title="Open Reduction and Volar Locking Plate Fixation of Unstable Distal Radius Fractures",
        authors=["Orbay JL", "Touhami AM", "Badia A"],
        doi="10.1016/j.jhsa.2004.04.010",
        publication_year=2004,
        journal="Journal of Hand Surgery",
        source_url="https://doi.org/10.1016/j.jhsa.2004.04.010"
    )
    paper_2_payload = ResearchPaperCreate(
        title="Predictive Factors for Loss of Reduction in Distal Radius Fractures",
        authors=["Mackenney PJ", "McQueen MM", "Elton R"],
        doi="10.2106/00004623-200601000-00007",
        publication_year=2006,
        journal="Journal of Bone and Joint Surgery",
        source_url="https://doi.org/10.2106/00004623-200601000-00007"
    )
    paper_1 = create_paper_endpoint(paper_1_payload, db=db, current_user=researcher_user)
    paper_2 = create_paper_endpoint(paper_2_payload, db=db, current_user=researcher_user)
    assert paper_1.id is not None and paper_2.id is not None

    # Link both papers to the case study
    link_paper(
        case_id=draft_case.id,
        payload=CaseStudyLinkPaperRequest(
            paper_id=paper_1.id,
            relevance_notes="Seminal biomechanical evaluation establishing stability of fixed-angle volar plate constructs."
        ),
        db=db,
        current_user=researcher_user
    )
    updated_cs = link_paper(
        case_id=draft_case.id,
        payload=CaseStudyLinkPaperRequest(
            paper_id=paper_2.id,
            relevance_notes="Clinical scoring criteria for instability and secondary displacement risks."
        ),
        db=db,
        current_user=researcher_user
    )

    assert len(updated_cs.supporting_research_papers) == 2, "Requirement 12 Failed: Expected 2 linked research papers"
    linked_dois = {p.doi for p in updated_cs.supporting_research_papers}
    assert paper_1.doi in linked_dois and paper_2.doi in linked_dois, "Both papers must be linked"
    print(f"    [PASSED] Successfully linked {len(updated_cs.supporting_research_papers)} peer-reviewed papers via many-to-many junction.")

    # =========================================================================
    # STAGE 3: Associating Supplementary Radiograph (Multi-View Radiographs)
    # =========================================================================
    print("\n--> STAGE 3: Associating Supplementary Orthogonal Radiograph View...")
    cs_with_multi_xray = link_xray(
        case_id=draft_case.id,
        payload=CaseStudyLinkXrayRequest(
            xray_id=xray_lateral.id,
            is_primary_view=False,
            view_label="Lateral Projection (Volar Tilt & Dorsal Comminution Assessment)"
        ),
        db=db,
        current_user=doctor_reviewer
    )
    assert len(cs_with_multi_xray.associated_xrays) == 2, "Requirement 2 Failed: Case should now have 2 X-ray views"
    primary_views = [x for x in cs_with_multi_xray.associated_xrays if x.is_primary_view]
    supp_views = [x for x in cs_with_multi_xray.associated_xrays if not x.is_primary_view]
    assert len(primary_views) == 1 and len(supp_views) == 1
    print(f"    [PASSED] Associated 2 orthogonal projections (AP & Lateral) with secure signed URLs.")

    # =========================================================================
    # STAGE 4: Role-Based Access on Unpublished Drafts
    # =========================================================================
    print("\n--> STAGE 4: Verifying Role-Based Access Rules on Unpublished Drafts...")
    
    # 1. Student attempts to directly retrieve unpublished draft -> Must be forbidden
    student_forbidden = False
    try:
        get_case_study(case_id=draft_case.id, db=db, current_user=student_user)
    except HTTPException as e:
        if e.status_code == 403:
            student_forbidden = True
    assert student_forbidden, "Unpublished draft must NOT be accessible to medical students or public viewers!"

    # 2. Student lists Academy cases -> Should return empty (draft hidden)
    student_catalog = list_cases(
        db=db,
        current_user=student_user,
        page=1,
        page_size=10
    )
    assert student_catalog.total == 0, "Unpublished draft must NOT appear in student search listings!"

    # 3. Specialist reviewer lists cases -> Can see pending drafts
    reviewer_catalog = list_cases(
        db=db,
        current_user=doctor_reviewer,
        review_status=ReviewStatus.PENDING,
        page=1,
        page_size=10
    )
    assert reviewer_catalog.total == 1, "Reviewers must be able to view pending drafts."
    print("    [PASSED] Draft visibility successfully restricted to specialist clinical staff.")

    # =========================================================================
    # STAGE 5: Specialist Clinical Review & Content Curation
    # =========================================================================
    print("\n--> STAGE 5: Qualified Orthopaedic Specialist Review & Separate Content Curation...")
    review_req = CaseStudyReviewRequest(
        decision=ReviewStatus.APPROVED,
        reviewer_comments="AI analysis synthesized the radiographic landmarks accurately. Enhanced the discussion of the watershed line and EPL tendon rupture risk.",
        reviewer_corrections_summary="Added specific millimeter thresholds for intra-articular step-off and refined rehabilitation timing.",
        reviewed_case_description="Specialist-Curated: 58-year-old active adult presenting following high-energy fall onto dorsiflexed hand. AP and lateral radiographs reveal a displaced intra-articular distal radius fracture (Frykman VII / AO 23-C2).",
        reviewed_radiographic_observations=[
            {"finding": "Complete extra-articular metaphyseal comminution with intra-articular extension into sigmoid notch", "severity": "High"},
            {"finding": "Dorsal radial tilt of 22 degrees (normal volar tilt 11 degrees)", "severity": "Significant deformity"},
            {"finding": "Radial height shortened by 4.2mm compared to contralateral norm", "severity": "Operative indication"}
        ],
        reviewed_anatomical_explanation="The distal radius articulates with the scaphoid and lunate fossae. Restoration of the subchondral joint surface within 1mm is critical to prevent post-traumatic radiocarpal arthrosis.",
        reviewed_treatment_education="Indications for open reduction and internal fixation (ORIF) with a pre-contoured anatomical volar locking plate include intra-articular step-off > 2mm, dorsal tilt > 10 degrees, or metaphyseal comminution.",
        reviewed_possible_complications=[
            {"complication": "Extensor pollicis longus (EPL) attrition or rupture", "risk_level": "Moderate (prominent distal dorsal screw tips)"},
            {"complication": "Median nerve neuropraxia in carpal tunnel", "risk_level": "Acute monitoring required"},
            {"complication": "Complex Regional Pain Syndrome (CRPS)", "risk_level": "Low with early passive digit mobilization"}
        ],
        reviewed_rehabilitation_info="Immediate active finger and shoulder range of motion on Post-Op Day 1. Wrist immobilization in removable orthosis for 10-14 days until suture removal, followed by supervised occupational therapy.",
        publish_immediately=False  # Keep draft until explicit publish call
    )

    reviewed_case = review_case(
        case_id=draft_case.id,
        payload=review_req,
        db=db,
        current_user=doctor_reviewer
    )

    # Verify Strict Content Separation
    assert reviewed_case.is_expert_reviewed is True, "Requirement 15 Failed: Must be expert reviewed"
    assert reviewed_case.review_status == ReviewStatus.APPROVED, "Requirement 15 Failed: Status must be approved"
    assert reviewed_case.reviewer_id == doctor_reviewer.id
    assert reviewed_case.reviewer_comments == review_req.reviewer_comments, "Requirement 16 Failed: Comments"
    assert reviewed_case.reviewer_corrections_summary == review_req.reviewer_corrections_summary, "Requirement 16 Failed: Corrections"
    
    # Original AI draft content must remain completely unchanged!
    assert reviewed_case.ai_case_description == draft_case.ai_case_description, "CRITICAL: AI draft must never be overwritten!"
    assert reviewed_case.ai_anatomical_explanation == draft_case.ai_anatomical_explanation
    
    # Reviewed content must be populated in dedicated columns!
    assert reviewed_case.reviewed_case_description == review_req.reviewed_case_description
    assert reviewed_case.reviewed_anatomical_explanation == review_req.reviewed_anatomical_explanation
    assert len(reviewed_case.reviewed_possible_complications) == 3
    assert reviewed_case.publication_status == PublicationStatus.DRAFT, "Publication status remains draft as requested"

    print(f"    [PASSED] Specialist review committed by: {doctor_reviewer.name}")
    print(f"    [PASSED] Strict separation verified: AI draft intact; expert text stored separately.")

    # =========================================================================
    # STAGE 6: Publication to Veyra Academy
    # =========================================================================
    print("\n--> STAGE 6: Publishing Approved Case Study to Veyra Academy...")
    publish_req = CaseStudyPublishRequest(publication_status=PublicationStatus.PUBLISHED)
    published_case = publish_case(
        case_id=draft_case.id,
        payload=publish_req,
        db=db,
        current_user=doctor_reviewer
    )

    assert published_case.publication_status == PublicationStatus.PUBLISHED, "Requirement 17 Failed: Must be published"
    assert published_case.published_at is not None, "Requirement 17 Failed: Published timestamp missing"
    print(f"    [PASSED] Case study published to Veyra Academy at {published_case.published_at}")

    # =========================================================================
    # STAGE 7: Public and Student Access to Published Case
    # =========================================================================
    print("\n--> STAGE 7: Verifying Medical Student Access to Published Academy Case...")
    student_view = get_case_study(case_id=draft_case.id, db=db, current_user=student_user)
    
    assert student_view.id == draft_case.id
    assert student_view.publication_status == PublicationStatus.PUBLISHED
    assert len(student_view.associated_xrays) == 2
    assert len(student_view.supporting_research_papers) == 2
    assert "watershed line" in student_view.reviewer_comments.lower()
    assert "disclaimer" in student_view.model_dump()
    print("    [PASSED] Student can access approved case with complete clinical curation and signed X-ray URLs.")

    # =========================================================================
    # STAGE 8: Multi-Attribute Academy Search & Filters
    # =========================================================================
    print("\n--> STAGE 8: Testing Multi-Attribute Academy Search Filters...")
    
    # 1. Search by anatomical region
    res_anatomy = list_cases(anatomical_region="upper_limb", db=db, current_user=student_user)
    assert len(res_anatomy.items) == 1, "Search by upper_limb should find the case"

    res_empty_anatomy = list_cases(anatomical_region="lower_limb", db=db, current_user=student_user)
    assert len(res_empty_anatomy.items) == 0, "Search by lower_limb should return 0 results"

    # 2. Search by fracture classification
    res_fracture = list_cases(suspected_fracture_type="distal_radius_fracture", db=db, current_user=student_user)
    assert len(res_fracture.items) == 1, "Search by distal_radius_fracture should find the case"

    # 3. Search by normal vs fracture positive
    res_pos = list_cases(is_fracture_positive=True, db=db, current_user=student_user)
    assert len(res_pos.items) == 1
    res_norm = list_cases(is_fracture_positive=False, db=db, current_user=student_user)
    assert len(res_norm.items) == 0

    # 4. Free-text search matching reviewed clinical content
    res_keyword = list_cases(search_query="volar locking plate", db=db, current_user=student_user)
    assert len(res_keyword.items) == 1, "Free-text search should match text in reviewed treatment education"
    print("    [PASSED] Multi-attribute educational search (anatomy, fracture type, text query) passed.")

    # =========================================================================
    # STAGE 9: Full Immutable Revision History Audit Trail
    # =========================================================================
    print("\n--> STAGE 9: Verifying Immutable Revision History Audit Trail...")
    revisions = get_case_revisions(case_id=draft_case.id, db=db, current_user=doctor_reviewer)
    
    assert len(revisions) == 3, f"Expected 3 historical revisions, found {len(revisions)}"
    
    # Revisions are ordered descending: Rev 3 -> Rev 2 -> Rev 1
    rev_3 = revisions[0]
    rev_2 = revisions[1]
    rev_1 = revisions[2]

    assert rev_3.revision_number == 3
    assert "published" in rev_3.change_summary.lower()
    assert rev_3.publication_status == PublicationStatus.PUBLISHED

    assert rev_2.revision_number == 2
    assert "clinical review" in rev_2.change_summary.lower()
    assert rev_2.review_status == ReviewStatus.APPROVED

    assert rev_1.revision_number == 1
    assert "synthesis" in rev_1.change_summary.lower()
    assert rev_1.snapshot_content["is_expert_reviewed"] is False

    print("    [PASSED] Complete revision history verified:")
    for r in revisions:
        print(f"      - Revision #{r.revision_number}: {r.change_summary} ({r.created_at})")

    # =========================================================================
    # STAGE 10: Patient Privacy & De-identification Integrity
    # =========================================================================
    print("\n--> STAGE 10: Verifying Complete De-identification & Patient Privacy...")
    dump = student_view.model_dump_json()
    assert "patient_id" not in dump, "Case study response must NOT expose patient IDs!"
    assert "mrn" not in dump.lower(), "Case study response must NOT expose MRN!"
    assert "social_security" not in dump.lower()
    assert "dob" not in dump.lower()
    print("    [PASSED] Confirmed: Case studies exist as independent educational records with zero patient PII.")

    print("\n" + "="*80)
    print(" ALL 17 VEYRA ACADEMY CASE STUDY REQUIREMENTS SUCCESSFULLY VERIFIED (10/10 PASS)")
    print("="*80 + "\n")

if __name__ == "__main__":
    run_academy_verification()
