class BackendError(RuntimeError):
    pass


class BackendUnavailable(BackendError):
    pass
