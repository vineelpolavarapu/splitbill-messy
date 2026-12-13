from fastapi import Request
from fastapi.responses import JSONResponse


def register_error_handlers(app):
    @app.exception_handler(LookupError)
    def _not_found(request: Request, exc: LookupError):
        return JSONResponse(status_code=404, content={"detail": str(exc) or "not found"})

    @app.exception_handler(ValueError)
    def _invalid(request: Request, exc: ValueError):
        return JSONResponse(status_code=422, content={"detail": str(exc) or "invalid"})
