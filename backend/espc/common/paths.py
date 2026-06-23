"""Canonical filesystem locations for the ESPC project.

PROJECT_ROOT is the repository root (the folder holding CLAUDE.md, samples/, backend/).
"""

from pathlib import Path

# backend/espc/common/paths.py -> parents[3] == project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = PROJECT_ROOT / "backend"
SAMPLES_DIR = PROJECT_ROOT / "samples"

# Sample source files (also the per-client upload targets later).
MATRIX_XLSX = SAMPLES_DIR / "Matrix.xlsx"
CONTRACT_DOCX = SAMPLES_DIR / "contract.docx"
LOA_DOCX = SAMPLES_DIR / "LoA.docx"
ANNEX_XLSX = SAMPLES_DIR / "Annex.xlsx"
SCHEDULE_PDF = SAMPLES_DIR / "Schedule.pdf"
IGA_PDF = SAMPLES_DIR / "IGA.pdf"
STAKEHOLDERS_XLSX = SAMPLES_DIR / "stakeholder_and_commplan.xlsx"
