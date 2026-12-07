"""Errors raised by the services.

Upload, analysis, and the CLI raise these when a file, a prompt, or a model
run cannot be used. The API maps the extraction errors to HTTP responses, and
the CLI prints the message and exits. Nothing in this module imports the API
or the database.
"""


class AitosError(Exception):
    """Base error for service failures."""


class InputFileError(AitosError):
    """The input file is missing or unreadable."""


class UnsupportedFileError(AitosError):
    """The extension is not txt, pdf, or docx, or Tika refused the file."""


class EmptyTextError(AitosError):
    """Extraction produced only whitespace."""


class ExtractionFailedError(AitosError):
    """Tika, pypdf, or mammoth raised while reading the file."""


class PromptError(AitosError):
    """A prompt template could not be loaded or rendered."""


class PromptNotFoundError(PromptError):
    """No prompt file matched the requested name or path."""


class PromptModelMissingError(PromptError):
    """The prompt file does not name a model."""


class OllamaError(AitosError):
    """Generation failed or the model returned nothing."""


class UnknownProviderError(AitosError):
    """No configured provider has this id."""


class ProviderOperationError(AitosError):
    """This provider cannot pull or delete models."""
