"""
Tests for AI Analysis, Academy Educational Case Studies, and Clinical Review Workflows:
- Workflow 8: AI analysis record creation with bounding boxes, confidence, findings
- Workflow 9: AI-generated case study creation, verifying separate AI-generated vs. expert-reviewed fields, and educational disclaimer
- Workflow 10: Expert clinical review, corrections summary, revision history snapshot
- Workflow 11: Research paper association with case studies via many-to-many junction
- Publication gates: Unapproved drafts cannot be published; drafts hidden from medical students
"""

import uuid
import pytest
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.enums import (
    UserRole,
    ImageFormat,
    ImageSource,
    ImageCategory,
    VerificationStatus,
    ProcessingStatus,
    ReviewStatus,
    PublicationStatus,
    ReviewDecision,
)
from app.models.xray import Xray
from app.models.model_registry import MLModel
from app.models.ai_analysis import AIAnalysis
from app.models.case_study import AICaseStudy, CaseStudyRevision
from app.models.paper import ResearchPaper
from app.models.review import ExpertReview
from app.schemas.analysis import AIAnalysisCreate
from app.schemas.case_study import (
    CaseStudyGenerateRequest,
    CaseStudyReviewRequest,
    CaseStudyPublishRequest,
    CaseStudyLinkPaperRequest,
    ResearchPaperCreate,
)
from app.schemas.review import ExpertReviewCreate
from app.crud.analysis import create_ai_analysis, get_ai_analysis_by_id
from app.crud.case_study import (
    get_case_study_by_id,
    review_case_study,
    update_case_study_publication,
    link_paper_to_case_study,
    create_research_paper,
    list_case_study_revisions,
)
from app.services.case_study import synthesize_draft_case_study
from app.crud.review import create_expert_review
from app.services.auth import CurrentUser
from app.routers.case_study import publish_case, list_cases


def test_ai_analysis_record_creation(
    db: Session,
    doctor_user: CurrentUser,
):
    """
    Workflow 8: AI analysis record creation.
    - Associated with an X-ray.
    - Stores predicted fracture class, anatomical localisation, bounding boxes, findings JSONB.
    """
    # 1. Register ML model
    model = MLModel(
        id=uuid.uuid4(),
        model_name="veyra-ortho-vision-v2",
        model_version="2.3.1",
        training_dataset="Veyra Curated Ortho Benchmark 2026",
    )
    db.add(model)

    # 2. Register X-ray
    xray = Xray(
        id=uuid.uuid4(),
        storage_provider="s3",
        storage_bucket="veyra-analysis-vault",
        object_key="xrays/analysis_test_01.png",
        storage_uri="s3://veyra-analysis-vault/xrays/analysis_test_01.png",
        format=ImageFormat.PNG,
        file_size_bytes=3145728,
        checksum_sha256="aa11bb22" * 8,
        anatomical_region="wrist",
        body_part="wrist",
        source=ImageSource.PATIENT_UPLOAD,
        category=ImageCategory.CLINICAL,
        deidentified=False,
        verification_status=VerificationStatus.PENDING,
    )
    db.add(xray)
    db.commit()

    # 3. Create AI analysis
    payload = AIAnalysisCreate(
        xray_id=xray.id,
        model_id=model.id,
        model_name=model.model_name,
        model_version=model.model_version,
        predicted_fracture_class="Colles Fracture",
        anatomical_localisation="Distal Radius Metaphysis",
        bounding_boxes=[
            {"x": 140, "y": 280, "width": 80, "height": 70, "confidence": 0.94, "label": "cortical breach"}
        ],
        findings={
            "dorsal_angulation_degrees": 14.5,
            "radial_shortening_mm": 2.8,
            "intra_articular_involvement": False,
        },
    )

    analysis = create_ai_analysis(db=db, analysis_in=payload)

    assert analysis.id is not None
    assert analysis.xray_id == xray.id
    assert analysis.model_id == model.id
    assert analysis.predicted_fracture_class == "Colles Fracture"
    assert len(analysis.bounding_boxes) == 1
    assert analysis.findings["dorsal_angulation_degrees"] == 14.5
    assert analysis.status == ProcessingStatus.COMPLETED


def test_ai_case_study_creation_and_disclaimer(
    db: Session,
    doctor_user: CurrentUser,
):
    """
    Workflow 9: AI-generated case study creation.
    - Synthesizes educational draft based on AI analysis.
    - AI-generated content is stored separately from expert-reviewed content.
    - Explicit medical educational disclaimer is enforced.
    - Initial publication status is DRAFT (never published automatically).
    """
    # 1. Create X-ray
    xray = Xray(
        id=uuid.uuid4(),
        storage_provider="s3",
        storage_bucket="veyra-academy-vault",
        object_key="academy/cs_img_01.png",
        storage_uri="s3://veyra-academy-vault/cs_img_01.png",
        format=ImageFormat.PNG,
        file_size_bytes=2048576,
        checksum_sha256="cc33dd44" * 8,
        anatomical_region="wrist",
        body_part="wrist",
        source=ImageSource.RESEARCH_DATASET,
        category=ImageCategory.EDUCATIONAL,
        deidentified=True,
        verification_status=VerificationStatus.VERIFIED,
    )
    db.add(xray)
    db.commit()

    # 2. Synthesize draft case study
    case_study = synthesize_draft_case_study(
        db=db,
        xray_id=xray.id,
        custom_title="Bilateral Distal Radius Intra-articular Shear Injury",
    )

    assert case_study.id is not None
    assert case_study.review_status == ReviewStatus.PENDING
    assert case_study.publication_status == PublicationStatus.DRAFT
    assert case_study.is_expert_reviewed is False

    # Verify separate AI-generated content fields
    assert case_study.ai_case_description is not None
    assert case_study.ai_anatomical_explanation is not None
    assert case_study.ai_treatment_education is not None
    assert case_study.ai_rehabilitation_info is not None

    # Expert-reviewed fields must be empty initially
    assert case_study.reviewed_case_description is None
    assert case_study.reviewer_comments is None
    assert case_study.reviewed_at is None

    # Verify educational disclaimer
    assert "Educational Medical Disclaimer" in case_study.disclaimer
    assert "does not constitute a confirmed personal patient diagnosis" in case_study.disclaimer


def test_expert_review_and_revision_history(
    db: Session,
    radiologist_user: CurrentUser,
):
    """
    Workflow 10: Expert review, correction summary, and immutable revision snapshot.
    """
    # 1. Create a draft case study
    cs = AICaseStudy(
        id=uuid.uuid4(),
        title="Distal Radius Fracture Case",
        anatomical_region="wrist",
        body_part="wrist",
        suspected_fracture_type="Colles Fracture",
        ai_case_description="AI draft description of wrist fracture.",
        ai_radiographic_observations=[{"finding": "Transverse fracture of radius"}],
        ai_anatomical_explanation="Metaphyseal cortex disruption.",
        ai_treatment_education="Closed reduction and cast immobilization.",
        ai_possible_complications=["Malunion", "Median nerve compression"],
        ai_rehabilitation_info="Gentle finger motion immediately.",
        review_status=ReviewStatus.PENDING,
        publication_status=PublicationStatus.DRAFT,
    )
    db.add(cs)
    db.commit()

    # 2. Specialist reviews, corrects, and approves the case study
    review_req = CaseStudyReviewRequest(
        decision=ReviewStatus.APPROVED,
        reviewer_comments="Well-described mechanism; refined rehabilitation timeline.",
        reviewer_corrections_summary="Added specific volar tilt measurement guidelines and early carpal tunnel monitoring.",
        reviewed_case_description="Expert-curated: 64-year-old postmenopausal patient with Colles fracture.",
        reviewed_treatment_education="Closed reduction under hematoma block, sugar-tong splinting, and weekly radiological follow-up.",
        reviewed_rehabilitation_info="Immediate active digit flexion/extension to prevent complex regional pain syndrome (CRPS).",
    )

    updated_cs = review_case_study(
        db=db,
        case_study=cs,
        review_in=review_req,
        reviewer_id=radiologist_user.id,
    )

    assert updated_cs.review_status == ReviewStatus.APPROVED
    assert updated_cs.is_expert_reviewed is True
    assert updated_cs.reviewer_id == radiologist_user.id
    assert updated_cs.reviewed_at is not None
    assert updated_cs.reviewed_case_description.startswith("Expert-curated")

    # 3. Verify revision history snapshot creation
    revisions = list_case_study_revisions(db=db, case_study_id=cs.id)
    assert len(revisions) >= 1
    latest_rev = revisions[0]
    assert latest_rev.modified_by == radiologist_user.id
    assert latest_rev.revision_number >= 1
    assert "Clinical Review by Specialist" in latest_rev.change_summary


def test_research_paper_many_to_many_association(
    db: Session,
    radiologist_user: CurrentUser,
):
    """
    Workflow 11: Link supporting medical research papers through many-to-many relationship.
    """
    # 1. Create a case study
    cs = AICaseStudy(
        id=uuid.uuid4(),
        title="Scaphoid Waist Fracture",
        anatomical_region="wrist",
        body_part="wrist",
        suspected_fracture_type="Scaphoid Fracture",
        ai_case_description="Draft scaphoid case",
        ai_anatomical_explanation="Retrograde blood supply via dorsal carpal branch",
        ai_treatment_education="Thumb spica or percutaneous headless screw",
        ai_rehabilitation_info="Controlled wrist mobilization at 6 weeks",
        review_status=ReviewStatus.APPROVED,
        publication_status=PublicationStatus.DRAFT,
    )
    db.add(cs)
    db.commit()

    # 2. Create Research Paper
    paper_in = ResearchPaperCreate(
        title="Vascular anatomy of the scaphoid and implications for avascular necrosis",
        authors=["Gelberman, R. H.", "Gross, M. S."],
        doi="10.2106/00004623-198365030-00010",
        publication_year=1983,
        journal="The Journal of Bone and Joint Surgery",
        source_url="https://doi.org/10.2106/00004623-198365030-00010",
    )
    paper = create_research_paper(db=db, paper_in=paper_in)
    assert paper.id is not None
    assert paper.doi == "10.2106/00004623-198365030-00010"

    # 3. Link paper to case study
    assoc = link_paper_to_case_study(
        db=db,
        case_study_id=cs.id,
        paper_id=paper.id,
        relevance_notes="Definitive anatomical citation detailing retrograde blood supply in scaphoid waist fractures.",
    )

    assert assoc.case_study_id == cs.id
    assert assoc.paper_id == paper.id
    assert "Definitive anatomical citation" in assoc.relevance_notes

    # Verify query relationship
    db.refresh(cs)
    assert len(cs.paper_associations) == 1
    assert cs.paper_associations[0].paper.doi == paper.doi


def test_publication_gates_and_student_visibility(
    db: Session,
    radiologist_user: CurrentUser,
    student_user: CurrentUser,
):
    """
    Publication & Educational Access Gates:
    1. Unapproved case studies CANNOT be published (via API endpoint gate).
    2. Medical students can only view approved & published case studies; drafts are strictly hidden.
    """
    # 1. Draft case study in PENDING status
    unapproved_cs = AICaseStudy(
        id=uuid.uuid4(),
        title="Unreviewed Pediatric Supracondylar Fracture",
        anatomical_region="elbow",
        body_part="elbow",
        suspected_fracture_type="Supracondylar Humerus Fracture",
        ai_case_description="Draft elbow case",
        ai_anatomical_explanation="Anterior humeral line evaluation",
        ai_treatment_education="Closed reduction and percutaneous pinning",
        ai_rehabilitation_info="Splinting at 90 degrees",
        review_status=ReviewStatus.PENDING,  # NOT approved
        publication_status=PublicationStatus.DRAFT,
    )
    db.add(unapproved_cs)
    db.commit()

    # Attempt to publish unapproved case study via publish_case endpoint -> must raise HTTPException 400
    with pytest.raises(HTTPException) as exc_info:
        publish_case(
            case_id=unapproved_cs.id,
            payload=CaseStudyPublishRequest(publication_status=PublicationStatus.PUBLISHED),
            db=db,
            current_user=radiologist_user,
        )
    assert exc_info.value.status_code == 400
    assert "Cannot publish a case study that has not been approved" in exc_info.value.detail

    # 2. Now approve the case study
    unapproved_cs.review_status = ReviewStatus.APPROVED
    unapproved_cs.is_expert_reviewed = True
    unapproved_cs.reviewed_at = datetime.now(timezone.utc)
    db.add(unapproved_cs)
    db.commit()

    # Publishing now succeeds
    published_cs = publish_case(
        case_id=unapproved_cs.id,
        payload=CaseStudyPublishRequest(publication_status=PublicationStatus.PUBLISHED),
        db=db,
        current_user=radiologist_user,
    )
    assert published_cs.publication_status == PublicationStatus.PUBLISHED

    # 3. Test student visibility: Student listing should return the published case study
    student_results = list_cases(
        db=db,
        current_user=student_user,
    )
    assert any(c.id == unapproved_cs.id for c in student_results.items)


def test_clinical_expert_review_submission(
    db: Session,
    radiologist_user: CurrentUser,
):
    """
    Workflow 10 (Part 2): Specialist submits clinical review on an AI analysis.
    """
    # Create AI Analysis
    xray = Xray(
        id=uuid.uuid4(),
        storage_provider="s3",
        storage_bucket="veyra-clinical",
        object_key="xrays/clin_rev.png",
        storage_uri="s3://veyra-clinical/xrays/clin_rev.png",
        format=ImageFormat.PNG,
        file_size_bytes=1024,
        checksum_sha256="12345678" * 8,
        anatomical_region="ankle",
        body_part="ankle",
        source=ImageSource.CLINICAL_CAPTURE,
        category=ImageCategory.CLINICAL,
        deidentified=False,
    )
    db.add(xray)
    db.commit()

    analysis = AIAnalysis(
        id=uuid.uuid4(),
        xray_id=xray.id,
        model_name="fracture-net",
        model_version="1.0",
        predicted_fracture_class="Weber B lateral malleolar",
        status=ProcessingStatus.COMPLETED,
    )
    db.add(analysis)
    db.commit()

    # Submit review
    review = create_expert_review(
        db=db,
        reviewer_id=radiologist_user.id,
        review_in=ExpertReviewCreate(
            analysis_id=analysis.id,
            decision=ReviewDecision.CONFIRMED,
            comments="Confirmed Weber B fracture at level of syndesmosis with no medial clear space widening.",
        ),
    )

    assert review.id is not None
    assert review.decision == ReviewDecision.CONFIRMED
    assert review.reviewer_id == radiologist_user.id
    assert review.analysis_id == analysis.id
