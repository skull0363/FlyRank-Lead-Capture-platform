import json

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.errors import NotFound
from app.repositories import widgets as widget_repo

router = APIRouter(tags=["public"])

JS = "application/javascript; charset=utf-8"


@router.get("/v1/loader.js")
def loader(request: Request, settings: Settings = Depends(get_settings)):
    """Stable URL, short cache: points at whichever bundle is current."""
    bundle = request.app.state.bundle
    return Response(
        bundle.loader_js(settings.public_base_url),
        media_type=JS,
        headers={"Cache-Control": "public, max-age=300"},
    )


@router.get("/v1/widget.{bundle_hash}.js")
def bundle(bundle_hash: str, request: Request):
    """Content-addressed URL: the content behind it never changes, so cache it forever."""
    current = request.app.state.bundle
    if bundle_hash != current.hash:
        raise NotFound("Unknown widget bundle version.", code="bundle_not_found")
    return Response(
        current.content, media_type=JS, headers={"Cache-Control": "public, max-age=31536000, immutable"}
    )


@router.get("/v1/w/{public_key}/config")
def widget_config(public_key: str, request: Request, db: Session = Depends(get_db)):
    widget = widget_repo.get_public(db, public_key)
    if widget is None:
        raise NotFound("Widget not found.", code="widget_not_found")
    etag = f'"w-{widget.id}-v{widget.version}"'
    headers = {"Cache-Control": "public, max-age=60", "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)  # "you already have this version"
    body = {
        "type": widget.type,
        "title": widget.title,
        "description": widget.description,
        "fields": widget.fields,
        "button_text": widget.button_text,
        "display_options": widget.display_options,
    }
    return Response(content=json.dumps(body), media_type="application/json", headers=headers)
