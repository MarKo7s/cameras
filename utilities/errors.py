"""Camera package exceptions."""


class CameraError(Exception):
    """Base error for camera operations."""


class CameraNotOpenError(CameraError):
    """Raised when an operation requires an open camera."""


class CameraNotStreamingError(CameraError):
    """Raised when an operation requires an active stream."""
