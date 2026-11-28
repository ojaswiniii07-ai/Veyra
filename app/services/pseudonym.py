"""
Veyra Platform - Pseudonymous ID Generator
Generates collision-resistant, cryptographically random pseudonyms.
Example: VYR-PT-202611-F8A2B9
"""
import secrets
from datetime import datetime, timezone

def generate_patient_pseudonym() -> str:
    """
    Generates a system-level pseudonym for patient identity decoupling.
    Format: VYR-PT-{YYYYMM}-{6 HEX CHARS}
    Zero linkage to patient PII or sequential user IDs.
    """
    date_part = datetime.now(timezone.utc).strftime("%Y%m")
    random_entropy = secrets.token_hex(3).upper()
    return f"VYR-PT-{date_part}-{random_entropy}"

def generate_research_subject_pseudonym() -> str:
    """
    Generates an anonymous subject identifier for research cohorts.
    Format: VYR-SUBJ-{YYYYMM}-{6 HEX CHARS}
    """
    date_part = datetime.now(timezone.utc).strftime("%Y%m")
    random_entropy = secrets.token_hex(3).upper()
    return f"VYR-SUBJ-{date_part}-{random_entropy}"
