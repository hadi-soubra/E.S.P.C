"""Shared exception types for the ESPC engine."""


class EspcError(Exception):
    """Base class for all ESPC engine errors."""


class MatrixError(EspcError):
    """Raised when Matrix.xlsx cannot be parsed into a valid field registry."""


class TemplateError(EspcError):
    """Raised when the contract template cannot be parsed or anchored."""
