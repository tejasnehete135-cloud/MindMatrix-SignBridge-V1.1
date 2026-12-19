class AppError(Exception):
    pass


class ValidationError(AppError):
    pass


class AuthenticationError(AppError):
    pass


class ResourceUnavailableError(AppError):
    pass


class ModelUnavailableError(ResourceUnavailableError):
    pass


class DatabaseError(AppError):
    pass


class ExternalServiceError(AppError):
    pass


class BridgeError(AppError):
    pass
