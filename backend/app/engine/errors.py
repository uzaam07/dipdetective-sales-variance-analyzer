class EngineError(Exception):
    """A problem with the user data that we can explain in plain words."""

    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
