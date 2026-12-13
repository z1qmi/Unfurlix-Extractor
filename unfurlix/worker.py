from PySide6.QtCore import QThread, Signal

from .extraction import Job
from .metadata import Cancelled, Problem


class Worker(QThread):
    message = Signal(str)

    def __init__(self, options):
        super().__init__()
        self.options = options
        self.outcome = "Failed"
        self.destination = None

    def run(self):
        job = Job(self.options, self.message.emit, self.isInterruptionRequested)
        try:
            self.destination = job.execute()
            self.outcome = "Complete"
        except Cancelled:
            self.outcome = "Cancelled"
            self.message.emit("Cancelled. No partial result was published.")
        except Problem as e:
            self.message.emit("Error · " + str(e))
        except OSError as e:
            self.message.emit(
                f"File operation failed (code {e.errno}). Check disk space, permissions and path lengths."
            )
        except Exception:
            self.message.emit(
                "Unexpected processing error. Check the inputs and try a shorter local output path."
            )
        finally:
            if job.work:
                self.message.emit(f"Work folder retained under the destination · {job.work.name}")
