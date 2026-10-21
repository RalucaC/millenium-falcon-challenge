class InvalidInput(Exception):
    """Invalid input file or data, with every problem found.

    `errors` maps a field path (e.g. ``"autonomy"``, ``"ROUTES row 3.TRAVEL_TIME"``,
    ``"bounty_hunters[1].day"``; ``""`` for the whole input) to a message.
    """

    def __init__(self, errors: dict[str, str]):
        super().__init__("; ".join(f"{path}: {message}" if path else message for path, message in errors.items()))
        self.errors = errors
