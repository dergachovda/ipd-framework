"""Exit codes and structured errors for the ipd CLI."""

EXIT_OK = 0
EXIT_CONFLICT = 2
EXIT_IO = 3
EXIT_NETWORK = 4


class IpdError(Exception):
    """Structured error mapped to SPEC.md exit codes and JSON error payloads."""

    def __init__(self, code: str, message: str, exit_code: int = EXIT_CONFLICT) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code
