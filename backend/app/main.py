import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.types import ASGIApp, Receive, Scope, Send

from . import admin, auth, billing, closing, imports, ledger, privacy, products, reports, team


class BodyLimit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        chunks = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            size += len(message["body"])
            if size > 5500000:
                return await JSONResponse({"detail": "Arquivo muito grande"}, 413)(scope, receive, send)
            chunks.append(message)
            if not message.get("more_body"):
                break

        async def replay():
            return chunks.pop(0) if chunks else await receive()

        await self.app(scope, replay, send)


app = FastAPI(title="RepasseFlow", version="0.1.0")
origins = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(BodyLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_credentials=True,
    allow_headers=["Content-Type"],
)
if auth.production and os.getenv("DEMO") == "1":
    raise RuntimeError("Demonstração indisponível")


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and origin not in origins:
            return JSONResponse({"detail": "Origem inválida"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(SQLAlchemyError)
async def db_error(request, exc):
    return JSONResponse({"detail": "Falha ao processar a operação"}, 500)


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(auth.router, prefix="/api")
app.include_router(reports.public, prefix="/api")
app.include_router(admin.router, prefix="/api")
app.include_router(billing.webhooks, prefix="/api")
app.include_router(team.public, prefix="/api")
for router in (
    imports.router,
    ledger.router,
    reports.router,
    products.router,
    team.router,
    closing.router,
    billing.router,
    privacy.router,
):
    app.include_router(router, prefix="/api/orgs/{org}")
