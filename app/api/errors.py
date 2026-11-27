from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from speechlab.errors import SpeechLabError


def install_handlers(app):
    @app.exception_handler(Exception)
    async def internal_error(request: Request, error: Exception):
        return JSONResponse(
            {
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Internal error; inspect local diagnostics",
                    "detail": None,
                }
            },
            status_code=500,
        )

    @app.exception_handler(SpeechLabError)
    async def domain_error(request: Request, error: SpeechLabError):
        return JSONResponse({"error": error.as_dict()}, status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error):
        return JSONResponse(
            {
                "error": {
                    "code": "INVALID_REQUEST",
                    "message": "Invalid request options or annotation",
                    "detail": None,
                }
            },
            status_code=422,
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error):
        return JSONResponse(
            {"error": {"code": "HTTP_ERROR", "message": str(error.detail), "detail": None}},
            status_code=error.status_code,
        )
