class PulseError(Exception):
    """Base class for expected, user-facing errors."""


class ConfigError(PulseError):
    """Missing or invalid configuration."""


class ProviderError(PulseError):
    """The model provider failed. `category` is one of:
    quota, auth, model, network, safety, format, other."""

    def __init__(self, category: str, message: str):
        super().__init__(message)
        self.category = category
