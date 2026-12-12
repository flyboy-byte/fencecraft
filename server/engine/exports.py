"""Keep long-running ranch downloads from occupying the whole database pool."""

import anyio
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

CSV_SLOTS = 2


def csv_cell(value):
    """Keep user text literal in spreadsheet imports; leave numeric cells and empty text unchanged."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        return "'" + value
    return value


class RanchCSV(StreamingResponse):
    def __init__(self, filename, rows, slots):
        self.rows = rows
        self.slots = slots
        super().__init__(rows, media_type="text/csv",
                         headers={"Content-Disposition": f'attachment; filename="{filename}"'})

    async def __call__(self, scope, receive, send):
        if not self.slots.acquire(blocking=False):
            busy = JSONResponse({"detail": "Ranch exports are busy. Try again shortly."}, status_code=503,
                                headers={"Retry-After": "5", "Cache-Control": "no-store"})
            await busy(scope, receive, send)
            return
        try:
            await super().__call__(scope, receive, send)
        finally:
            try:
                # A client can disconnect with the generator suspended inside a database cursor.
                with anyio.CancelScope(shield=True):
                    await run_in_threadpool(self.rows.close)
            finally:
                self.slots.release()
