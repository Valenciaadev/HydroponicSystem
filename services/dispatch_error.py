class DispatchError(RuntimeError):
    """A persisted command could not be accepted by its adapter."""

    def __init__(self, message, *, command=None):
        super().__init__(message)
        self.command = command
        self.actuator_command_id = (
            command.get("actuator_command_id")
            if command is not None
            else None
        )
