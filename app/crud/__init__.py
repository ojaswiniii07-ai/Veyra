"""
Veyra Platform - CRUD Layer Export
"""
from app.crud.patient import (
    create_patient,
    get_patient,
    get_patient_by_pseudonym,
    get_patient_by_user_id,
    list_patients,
    update_patient,
)
from app.crud.consent import (
    create_consent_record,
    get_active_consents,
    has_active_consent,
    withdraw_consent,
)
from app.crud.xray import (
    create_xray_record,
    get_xray_by_id,
    list_xrays_for_patient,
    query_xrays,
    update_xray_verification,
    add_processing_event,
    generate_xray_signed_url,
)
from app.crud.research import (
    create_research_submission,
    get_submission_by_id,
    list_submissions,
    review_submission,
    withdraw_submission,
    create_reference_dataset,
    get_reference_dataset_by_id,
    list_reference_datasets,
    get_dataset_stats,
    promote_submission_to_dataset,
    add_direct_dataset_entry,
    list_dataset_entries,
    record_annotation_correction,
    log_dataset_modification,
    list_dataset_modifications,
)
from app.crud.analysis import (
    create_ai_analysis,
    get_ai_analysis_by_id,
    list_ai_analyses,
    update_ai_analysis_status,
)
from app.crud.review import (
    create_expert_review,
    get_expert_review_by_id,
    list_expert_reviews,
)
from app.crud.model_registry import (
    create_ml_model,
    get_ml_model_by_id,
    get_ml_model_by_name_version,
    list_ml_models,
    update_model_deployment_status,
)
from app.crud.audit import (
    get_audit_log_by_id,
    list_audit_logs,
)

__all__ = [
    "create_patient",
    "get_patient",
    "get_patient_by_pseudonym",
    "get_patient_by_user_id",
    "list_patients",
    "update_patient",
    "create_consent_record",
    "get_active_consents",
    "has_active_consent",
    "withdraw_consent",
    "create_xray_record",
    "get_xray_by_id",
    "list_xrays_for_patient",
    "query_xrays",
    "update_xray_verification",
    "add_processing_event",
    "generate_xray_signed_url",
    "create_research_submission",
    "get_submission_by_id",
    "list_submissions",
    "review_submission",
    "withdraw_submission",
    "create_reference_dataset",
    "get_reference_dataset_by_id",
    "list_reference_datasets",
    "get_dataset_stats",
    "promote_submission_to_dataset",
    "add_direct_dataset_entry",
    "list_dataset_entries",
    "record_annotation_correction",
    "log_dataset_modification",
    "list_dataset_modifications",
    "create_ai_analysis",
    "get_ai_analysis_by_id",
    "list_ai_analyses",
    "update_ai_analysis_status",
    "create_expert_review",
    "get_expert_review_by_id",
    "list_expert_reviews",
    "create_ml_model",
    "get_ml_model_by_id",
    "get_ml_model_by_name_version",
    "list_ml_models",
    "update_model_deployment_status",
    "get_audit_log_by_id",
    "list_audit_logs",
]
