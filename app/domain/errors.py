class Failure(Exception):
    def __init__(self, status: int = 503) -> None:
        self.status = status
