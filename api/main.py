"""Upload API: run `python -m uvicorn api.main:app` from the project folder."""

from fastapi import Depends, FastAPI, Header, HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from api.routes import extraction, uploads


def block_cross_site(sec_fetch_site: str | None = Header(None)):
    # Stops other web pages posting files here through the user's browser.
    if sec_fetch_site not in (None, "same-origin", "none"):
        raise HTTPException(403, "Cross-site requests are not allowed")


# There is no authentication, so keep this bound to localhost.
app = FastAPI(title="Invoice upload API", dependencies=[Depends(block_cross_site)])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.include_router(uploads.router)
app.include_router(extraction.router)
