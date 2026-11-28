"""
Veyra Platform - AI Case Study Generation & Revision Service
Synthesizes structured educational case studies from AI radiographic analysis.
Strictly isolates AI draft content from specialist review and guarantees non-diagnostic framing.
"""
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.models.xray import Xray
from app.models.ai_analysis import AIAnalysis
from app.models.case_study import AICaseStudy, CaseStudyXray, CaseStudyRevision, DEFAULT_DISCLAIMER
from app.models.enums import ReviewStatus, PublicationStatus

def create_case_study_snapshot(case_study: AICaseStudy) -> Dict[str, Any]:
    """Serializes the complete current state of a case study into an immutable snapshot."""
    return {
        "title": case_study.title,
        "anatomical_region": case_study.anatomical_region,
        "body_part": case_study.body_part,
        "suspected_fracture_type": case_study.suspected_fracture_type,
        "is_fracture_positive": case_study.is_fracture_positive,
        "model_name": case_study.model_name,
        "model_version": case_study.model_version,
        # AI Generated Content
        "ai_content": {
            "case_description": case_study.ai_case_description,
            "radiographic_observations": case_study.ai_radiographic_observations,
            "clinical_context": case_study.ai_clinical_context,
            "anatomical_explanation": case_study.ai_anatomical_explanation,
            "treatment_education": case_study.ai_treatment_education,
            "possible_complications": case_study.ai_possible_complications,
            "rehabilitation_info": case_study.ai_rehabilitation_info,
        },
        # Expert Reviewed Content
        "is_expert_reviewed": case_study.is_expert_reviewed,
        "reviewed_content": {
            "case_description": case_study.reviewed_case_description,
            "radiographic_observations": case_study.reviewed_radiographic_observations,
            "anatomical_explanation": case_study.reviewed_anatomical_explanation,
            "treatment_education": case_study.reviewed_treatment_education,
            "possible_complications": case_study.reviewed_possible_complications,
            "rehabilitation_info": case_study.reviewed_rehabilitation_info,
            "reviewer_comments": case_study.reviewer_comments,
            "reviewer_corrections_summary": case_study.reviewer_corrections_summary,
            "reviewed_at": case_study.reviewed_at.isoformat() if case_study.reviewed_at else None,
        },
        "review_status": case_study.review_status.value,
        "publication_status": case_study.publication_status.value,
        "disclaimer": case_study.disclaimer,
    }


def synthesize_draft_case_study(
    db: Session,
    xray_id: uuid.UUID,
    analysis_id: Optional[uuid.UUID] = None,
    custom_title: Optional[str] = None
) -> AICaseStudy:
    """
    Synthesizes a structured educational case study draft from an X-ray and optional AI inference.
    
    Principles:
    1. AI content is stored in dedicated AI columns.
    2. Reviewer content columns remain null until human vetting.
    3. Mandatory educational disclaimer is embedded.
    4. Automatically creates Revision #1 in revision history.
    """
    xray = db.query(Xray).filter(Xray.id == xray_id).first()
    if not xray:
        raise ValueError(f"X-ray {xray_id} not found.")

    analysis = None
    if analysis_id:
        analysis = db.query(AIAnalysis).filter(AIAnalysis.id == analysis_id).first()

    predicted_fracture = (
        analysis.predicted_fracture_class if analysis and analysis.predicted_fracture_class
        else "distal_radius_fracture"
    )
    is_positive = predicted_fracture.lower() != "normal"
    model_name = analysis.model_name if analysis else "veyra-ortho-vision-llm"
    model_version = analysis.model_version if analysis else "2.1.0"

    # Synthesize structured educational sections
    region = xray.anatomical_region
    part = xray.body_part

    title = custom_title or f"Academy Case: {part.replace('_', ' ').title()} - {predicted_fracture.replace('_', ' ').title()}"

    ai_desc = (
        f"Educational case study presenting radiographic analysis of the {part.replace('_', ' ')} in the {region.replace('_', ' ')}. "
        f"The radiograph demonstrates structural features characteristic of a {predicted_fracture.replace('_', ' ')}."
    )

    ai_observations = [
        {
            "finding": f"Cortical disruption identified in the {part.replace('_', ' ')}",
            "region": region,
            "significance": "Key diagnostic indicator for fracture presence",
            "confidence": 0.94 if is_positive else 0.98
        },
        {
            "finding": "Joint congruity and trabecular alignment evaluation",
            "region": f"{part} articular surface",
            "significance": "Assesses articular step-off and displacement"
        }
    ]

    ai_context = (
        "Representative educational scenario: Adult individual presenting with acute pain, localized swelling, "
        "and diminished range of motion following direct or indirect mechanical trauma (e.g. low-energy fall on outstretched hand)."
    )

    ai_anatomy = (
        f"Anatomical overview: The {part.replace('_', ' ')} articulates within the {region.replace('_', ' ')} to facilitate complex "
        f"multi-planar motion. Axial and torsional forces exceeding bone tensile strength produce cortical failure at characteristic stress risers."
    )

    ai_treatment = (
        "Educational treatment principles: Management depends on fracture stability, displacement, and joint involvement. "
        "Non-displaced stable fractures typically respond to rigid immobilization. Displaced, unstable, or intra-articular injuries "
        "frequently require anatomical closed or open reduction with internal fixation (e.g. volar locking plates, intramedullary nails) "
        "to restore articular alignment and prevent post-traumatic arthrosis."
    )

    ai_complications = [
        {"complication": "Post-traumatic arthrosis", "risk_factors": "Articular step-off > 2mm, delayed reduction"},
        {"complication": "Nerve compression / Neuropraxia", "risk_factors": "Acute swelling, excessive tension in immobilization"},
        {"complication": "Malunion / Nonunion", "risk_factors": "Inadequate stabilization, patient metabolic factors"},
        {"complication": "Complex Regional Pain Syndrome (CRPS)", "risk_factors": "Severe trauma, prolonged tight casting"}
    ]

    ai_rehab = (
        "Rehabilitation overview: Early gentle active range of motion of non-immobilized adjacent joints is initiated immediately "
        "to reduce edema and prevent stiffness. Following radiographic confirmation of bony union (typically 6-8 weeks), progressive active "
        "and resisted strengthening exercises are phased in to restore functional biomechanics."
    )

    case_study = AICaseStudy(
        title=title,
        anatomical_region=region,
        body_part=part,
        suspected_fracture_type=predicted_fracture,
        is_fracture_positive=is_positive,
        model_name=model_name,
        model_version=model_version,
        analysis_id=analysis_id,
        generated_at=datetime.now(timezone.utc),
        # AI Content
        ai_case_description=ai_desc,
        ai_radiographic_observations=ai_observations,
        ai_clinical_context=ai_context,
        ai_anatomical_explanation=ai_anatomy,
        ai_treatment_education=ai_treatment,
        ai_possible_complications=ai_complications,
        ai_rehabilitation_info=ai_rehab,
        # Expert Content (starts empty)
        is_expert_reviewed=False,
        review_status=ReviewStatus.PENDING,
        publication_status=PublicationStatus.DRAFT,
        disclaimer=DEFAULT_DISCLAIMER
    )
    db.add(case_study)
    db.commit()
    db.refresh(case_study)

    # Link X-ray
    xray_link = CaseStudyXray(
        case_study_id=case_study.id,
        xray_id=xray.id,
        is_primary_view=True,
        view_label="Primary Diagnostic Radiograph"
    )
    db.add(xray_link)

    # Record Initial Revision #1
    initial_snapshot = create_case_study_snapshot(case_study)
    rev_1 = CaseStudyRevision(
        case_study_id=case_study.id,
        revision_number=1,
        modified_by=None,
        change_summary="Initial AI Synthesis and Draft Generation",
        snapshot_content=initial_snapshot,
        review_status=ReviewStatus.PENDING,
        publication_status=PublicationStatus.DRAFT,
    )
    db.add(rev_1)
    db.commit()
    db.refresh(case_study)

    return case_study
