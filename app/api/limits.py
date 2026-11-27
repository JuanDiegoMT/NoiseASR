from starlette.responses import JSONResponse


class BodyTooLarge(Exception):
    pass


class UploadLimit:
    """Bound multipart bytes before Starlette spools the complete upload."""

    def __init__(self, app, maximum=50 * 1024 * 1024 + 131072):
        self.app, self.maximum = app, maximum

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"] != "/api/jobs":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        length = headers.get(b"content-length")
        response = JSONResponse(
            {
                "error": {
                    "code": "UPLOAD_TOO_LARGE",
                    "message": "Upload exceeds 50 MiB plus bounded form overhead",
                    "detail": None,
                }
            },
            status_code=413,
        )
        if length and (not length.isdigit() or int(length) > self.maximum):
            return await response(scope, receive, send)
        total = 0
        exceeded = False

        async def limited_receive():
            nonlocal total, exceeded
            message = await receive()
            total += len(message.get("body", b""))
            if total > self.maximum:
                exceeded = True
                raise BodyTooLarge()
            return message

        async def limited_send(message):
            # FastAPI may translate an exception while parsing multipart into HTTP 400.
            # Suppress that translated response and preserve the upload contract's 413.
            if not exceeded:
                await send(message)

        try:
            await self.app(scope, limited_receive, limited_send)
        except BodyTooLarge:
            await response(scope, receive, send)
            return
        if exceeded:
            await response(scope, receive, send)
