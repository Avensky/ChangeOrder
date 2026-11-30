import os
from contextlib import contextmanager
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, File, Form, Header, HTTPException, UploadFile
from api.routes import session
from core.auth import Caller, require_roles
from schemas.changes import (
    ApprovalExchange,
    ApprovalSessionOut,
    Description,
    ChangeWithPhotos,
    EstimatorReview,
    GcDecision,
    PhotoLink,
    Severity,
    Status,
    SuggestionOut,
    SuggestionRequest,
    SuggestionResponse,
)
from ai import suggest as ai_suggest
from services import email, gc_session, prototype_workflow
from services.photos import delete_photo, key_company, photo_links, save_photo
from core.config import email_settings
from db.repository import Conflict, NotFound, default_company_id
from db.store_selector import store

# One set of workflow functions for both backends. The selected store is the
# repository on postgres; on the default sqlite it is the services/store.py
# module, which lacks the query and decision functions, so those come from
# services/prototype_workflow.py. Both raise the repository's NotFound/Conflict.
workflow = store if hasattr(store, "send_to_gc") else prototype_workflow

router = APIRouter(prefix="/api/v1", tags=["changes"])
router.include_router(session.router)
ProjectId = Literal["north-park", "harbor", "cedar"]

FIELD = require_roles("field")
ESTIMATOR = require_roles("estimator")
MANAGER = require_roles("manager")
STAFF = require_roles("field", "estimator", "manager")


@contextmanager
def _workflow_errors():
    """Map workflow errors to HTTP. Put outside atomic() so it rolls back first."""
    try:
        yield
    except NotFound as error:
        raise HTTPException(404, str(error) or "Not found") from None
    except Conflict as error:
        raise HTTPException(409, str(error)) from None


def _transaction(caller: Caller | None):
    """Open the workflow transaction for the caller's company (postgres).

    The prototype has one workspace and takes no company.
    """
    if caller is None:
        return workflow.atomic()
    return workflow.atomic(caller.company_id)


def _company_id(caller: Caller | None) -> int:
    return caller.company_id if caller else default_company_id()


def _with_photos(changes: list[dict], company_id: int | None, strict: bool = False) -> list[dict]:
    """Add each change's photo links (J9), signed in one batch for the list.

    Only photos of company_id are signed; the API checked the caller (staff:
    the verified token; GC: the link token) before this runs.

    If signing fails (storage down or paused), the changes are still returned,
    with no links: the change itself is saved and readable, and a 502 here would
    make the app retry a submission that already succeeded. The app asks
    /changes/{id}/photos again later. Only that route (strict) passes the 502 on.
    """
    keys = [key for c in changes for key in (c.get("photo_keys") or [])]
    try:
        links = {link["key"]: link for link in photo_links(keys, company_id)}
    except HTTPException:
        if strict:
            raise
        links = {}
    return [
        dict(c, photos=[links[k] for k in (c.get("photo_keys") or []) if k in links])
        for c in changes
    ]


def _with_photos_for_gc(change: dict) -> dict:
    """The GC has no company of their own: the change's keys name it."""
    keys = change.get("photo_keys") or []
    company = next((key_company(k) for k in keys if key_company(k) is not None), None)
    return _with_photos([change], company)[0]


def _actor_id(caller: Caller | None):
    return None if caller is None else caller.id


def _gc_address(result: dict | None) -> str:
    """Where the GC's email goes: the GC contact of the change's company (J10).

    The workflow returns it as gc_email (the company's GC user). GC_EMAIL is
    only the fallback, for the prototype and for a GC user with no email.
    """
    address = (result or {}).get("gc_email") or ""
    return address.strip() or email_settings()["gc_address"]


def _approval_link(token: str) -> str:
    base = os.getenv("APP_URL", "http://localhost:8081").rstrip("/")
    return f"{base}/approve?token={token}"


@router.post("/changes", response_model=ChangeWithPhotos, status_code=201)
async def submit_change(
    description: Annotated[Description, Form()],
    severity: Severity = Form(Severity.normal),
    photos: list[UploadFile] = File(...),
    title: Annotated[str, Form(max_length=120)] = "",
    project_id: ProjectId = Form("north-park"),
    submitted_by: Literal["contractor", "subcontractor"] = Form("contractor"),
    caller: Caller | None = Depends(FIELD),
):
    if not 1 <= len(photos) <= 10:
        raise HTTPException(422, "Attach between 1 and 10 photos.")
    keys = []
    company_id = _company_id(caller)
    try:
        # Upload first, then write the rows; if the write fails, the uploads
        # are removed again so no orphan photo is left in storage.
        for photo in photos:
            keys.append(await save_photo(photo, company_id))
        with _workflow_errors(), _transaction(caller):
            change = workflow.create_change(
                description,
                severity,
                keys,
                title.strip(),
                project_id,
                submitted_by,
                submitted_by_user_id=_actor_id(caller),
            )
    except BaseException:
        for key in keys:
            await delete_photo(key)
        raise
    finally:
        for photo in photos:
            await photo.close()
    return _with_photos([change], company_id)[0]


def _visible_to(caller: Caller | None, changes: list[dict]) -> list[dict]:
    """A field user sees only the changes they submitted (J10).

    The submitter's user id comes from the repository's change dict
    (submitted_by_user_id). A change without it is hidden from field users
    rather than shown: the list fails closed. The estimator and manager see
    every change in their company; the prototype (no sign-in) sees all.
    """
    if caller is None or caller.role != "field":
        return changes
    return [c for c in changes if c.get("submitted_by_user_id") == caller.id]


@router.get("/changes", response_model=list[ChangeWithPhotos])
def list_changes(status: Status | None = None, caller: Caller | None = Depends(STAFF)):
    with _workflow_errors(), _transaction(caller):
        changes = _visible_to(caller, workflow.list_changes(status))
    return _with_photos(changes, _company_id(caller))


@router.get("/changes/{change_id}/photos", response_model=list[PhotoLink])
def change_photos(change_id: str, caller: Caller | None = Depends(STAFF)):
    """Fresh links for one change's photos, when the ones the app has expired.

    404 for an unknown change, one of another company (the lookup is
    company-filtered) or, for a field user, someone else's change (the same
    scoping as the list), so the answer never reveals that a change exists.
    """
    with _workflow_errors(), _transaction(caller):
        c = workflow.get_change(change_id)
        if c is None or not _visible_to(caller, [c]):
            raise HTTPException(404, "Not found")
    return _with_photos([c], _company_id(caller), strict=True)[0]["photos"]


@router.post("/changes/{change_id}/review", response_model=ChangeWithPhotos)
def estimator_review(
    change_id: str,
    terms: EstimatorReview = Body(...),
    caller: Caller | None = Depends(ESTIMATOR),
):
    """The estimator saves scope, proposed cost and timeline, and sends it on.

    Reviewable from `submitted`, `in_review` and `authorized_to_proceed`: a
    fast-tracked change is authorized before the estimate exists, so it still
    needs its terms added afterwards.
    """
    with _workflow_errors(), _transaction(caller):
        if workflow.get_change(change_id) is None:
            raise HTTPException(404, "Not found")
        # Integer cents and the currency go through as given, never as a float.
        sent = workflow.send_to_gc(
            change_id,
            terms.scope,
            impact_days=terms.requested_timeline_days,
            actor_name=caller.name if caller else "Estimator",
            actor_user_id=_actor_id(caller),
            currency=terms.currency,
            proposed_cost_cents=terms.proposed_cost_cents,
        )
        link = _approval_link(sent["token"])
        c = workflow.get_change(change_id)
    # Email only after the transaction commits: a link is never sent for a
    # review that was rolled back, and a slow provider never holds the lock.
    subject, body = email.approval_request(c, link)
    sent_by_email = email.send(_gc_address(sent), subject, body)
    # The console link is the fallback and stays printed either way, so the
    # demo works with no email key and when the provider is down.
    print("GC LINK:", link, "(emailed)" if sent_by_email else "(not emailed)")
    return _with_photos([c], _company_id(caller))[0]


@router.post("/changes/{change_id}/authorize", response_model=ChangeWithPhotos)
def manager_authorize(change_id: str, caller: Caller | None = Depends(MANAGER)):
    """Fast track: the manager lets work start before the estimate exists.

    This authorizes work only. The GC still decides, so no timeout and no
    authorization here ever approves a change.
    """
    with _workflow_errors(), _transaction(caller):
        c = workflow.get_change(change_id)
        if c is None:
            raise HTTPException(404, "Not found")
        if c["severity"] != "high":
            raise HTTPException(409, "Only a high-priority change can be fast tracked")
        if c["status"] not in ("submitted", "in_review"):
            raise HTTPException(409, "This change is past the point of authorizing work")
        authorized = workflow.authorize_to_proceed(
            change_id,
            actor_name=caller.name if caller else "Manager",
            actor_user_id=_actor_id(caller),
        )
        c = workflow.get_change(change_id)
    # A heads-up only, sent after the commit. It carries no link, because there
    # is nothing to decide until the estimator adds the cost.
    subject, body = email.fast_track_notice(c)
    email.send(_gc_address(authorized), subject, body)
    return _with_photos([c], _company_id(caller))[0]


# The GC link is token-only: no staff account, and no role check. The page
# exchanges the emailed token once for a short-lived session (J8), so the token
# leaves the address bar, the history and the access logs. Every request looks
# the link up again, so an expired or revoked link stops working at once.
# Opening, exchanging or reloading never decides anything.

INVALID_LINK = "This link is not valid. It may have expired or been replaced by a newer one."
SESSION_ENDED = "This session has ended. Open the link in the email again."


def _session_token(authorization: str | None) -> str:
    """The link token inside an "Authorization: Bearer <session>" header, or 401."""
    scheme, _, session = (authorization or "").partition(" ")
    token = None
    if scheme.lower() == "bearer" and session.strip():
        token = gc_session.link_token(session.strip())
    if token is None:
        raise HTTPException(401, SESSION_ENDED, headers={"WWW-Authenticate": "Bearer"})
    return token


def _proposal(token: str):
    with workflow.atomic():
        c = workflow.change_for_token(token)
        if not c:
            raise HTTPException(404, INVALID_LINK)
        return c


@router.post("/approval-session/exchange", response_model=ApprovalSessionOut)
def exchange_link(body: ApprovalExchange):
    change = _with_photos_for_gc(_proposal(body.token))
    session, expires_at = gc_session.issue(body.token)
    return {"session": session, "expires_at": expires_at, "change": change}


@router.get("/approval-session/proposal", response_model=ChangeWithPhotos)
def session_proposal(authorization: str | None = Header(None)):
    return _with_photos_for_gc(_proposal(_session_token(authorization)))


def _recorded(token: str, decision: str) -> dict | None:
    """The answer for a decision that is already recorded, or None."""
    with workflow.atomic():
        c = workflow.change_for_token(token)
    wanted = ("approved",) if decision == "approved" else ("declined", "rejected")
    if c and c["status"] in wanted:
        return {"status": c["status"]}
    return None


def _decide(token: str, decision: str, key: str | None = None):
    """Record the GC's one decision. A retry with the same key gets the first answer.

    The database allows one decision per request, so a retry never records a
    second one. With a key, a retry that finds this same decision already
    recorded gets 200 and the same body instead of a 409, so a page that lost
    the first response does not show an error. A different decision is a 409.
    """
    link_hash = gc_session.token_hash(token)
    if key:
        seen = gc_session.idempotency_keys.get(link_hash, key)
        if seen is not None:
            # A replay still needs a live link: an expired or revoked link gets
            # the same 404 as any other request, never the remembered answer.
            _proposal(token)
            if seen[0] != decision:
                raise HTTPException(422, "This key was already used for a different decision")
            return seen[1]
    try:
        with _workflow_errors(), workflow.atomic():
            result = workflow.decide(token, decision)
    except HTTPException as error:
        # The key was forgotten (a restart) or two presses raced: fall back to
        # what is recorded. Same decision: the same answer. Otherwise the 409.
        replay = _recorded(token, decision) if key and error.status_code == 409 else None
        if replay is None:
            raise
        result = replay
    if key:
        gc_session.idempotency_keys.put(link_hash, key, decision, result)
    return result


def _key(body: GcDecision | None) -> str | None:
    return body.idempotency_key if body else None


@router.post("/approval-session/proposal/approve")
def session_approve(
    body: GcDecision | None = Body(None), authorization: str | None = Header(None)
):
    return _decide(_session_token(authorization), "approved", _key(body))


@router.post("/approval-session/proposal/decline")
def session_decline(
    body: GcDecision | None = Body(None), authorization: str | None = Header(None)
):
    return _decide(_session_token(authorization), "declined", _key(body))


# LEGACY: the token in the query string, which the merged GC page still uses.
# Remove when U8 moves the page onto /exchange and /proposal.
@router.get("/approval-session", response_model=ChangeWithPhotos)
def approval_session(token: str):
    return _with_photos_for_gc(_proposal(token))


@router.post("/approval-session/approve")
def client_approve(token: str, body: GcDecision | None = Body(None)):
    return _decide(token, "approved", _key(body))


@router.post("/approval-session/decline")
def client_decline(token: str, body: GcDecision | None = Body(None)):
    return _decide(token, "declined", _key(body))


@router.get("/notifications")
def notifications(to: str | None = None, caller: Caller | None = Depends(STAFF)):
    """The signed-in person's own notifications (J10).

    The recipient comes from the verified token, so `to` is ignored when
    someone is signed in. The prototype has no sign-in and still uses `to`.
    """
    with _transaction(caller):
        if caller is not None:
            return workflow.list_notifications(str(caller.id))
        if not to:
            raise HTTPException(422, "Say whose notifications: to=admin, contractor or client")
        return workflow.list_notifications(to)


@router.get("/projects/{project_id}/work-order")
def project_work_order(project_id: ProjectId, caller: Caller | None = Depends(STAFF)):
    # Derived from committed approvals: retries/reloads cannot double-count a change.
    with _transaction(caller):
        return workflow.work_order(project_id)


AI_UNAVAILABLE = "AI suggestions are not available. The office can enter cost and days manually."
AI_UNUSABLE = "The AI reply could not be used. Try again, or enter cost and days manually."
SUGGESTION_READERS = require_roles("estimator", "manager")


@contextmanager
def _suggestion_errors():
    """The workflow errors, plus a bad response or rating as 422."""
    with _workflow_errors():
        try:
            yield
        except ValueError as error:
            raise HTTPException(422, str(error)) from None


def _change_text(c: dict) -> str:
    """What the field reported: title and description. Text only, never photos."""
    return "\n".join(part.strip() for part in (c.get("title") or "", c["description"]) if part.strip())


@router.post("/changes/{change_id}/suggestion", response_model=SuggestionOut)
def suggest(
    change_id: str,
    request: SuggestionRequest,
    caller: Caller | None = Depends(ESTIMATOR),
):
    """Ask the AI worker (B9) for a scope flag and a cost range, store it, return it.

    Advice only: it sets no terms and no status, and the estimator still
    enters the cost. The worker takes text only, so no photo reaches the model.
    """
    with _workflow_errors(), _transaction(caller):
        c = workflow.get_change(change_id)
        if c is None:
            raise HTTPException(404, "Not found")
        if c["status"] not in ("submitted", "in_review"):
            raise HTTPException(409, "This change has already been reviewed")
        description = _change_text(c)
    # Outside the transaction, so a slow model never holds the change's lock.
    try:
        result = ai_suggest.suggest(
            change_description=description, original_proposal=request.original_scope
        )
    except ai_suggest.SuggestionUnavailable:
        raise HTTPException(503, AI_UNAVAILABLE) from None
    except ai_suggest.SuggestionError:
        raise HTTPException(502, AI_UNUSABLE) from None
    with _suggestion_errors(), _transaction(caller):
        return workflow.create_suggestion(
            change_id, result.as_repository_dict(), request.original_scope
        )


@router.get("/changes/{change_id}/suggestions", response_model=list[SuggestionOut])
def list_suggestions(change_id: str, caller: Caller | None = Depends(SUGGESTION_READERS)):
    """A change's suggestions, newest first, with the estimator's response if any."""
    with _workflow_errors(), _transaction(caller):
        return workflow.list_suggestions(change_id)


@router.post("/suggestions/{suggestion_id}/response", response_model=SuggestionOut)
def respond_to_suggestion(
    suggestion_id: str,
    body: SuggestionResponse,
    caller: Caller | None = Depends(ESTIMATOR),
):
    """Record accepted, edited or dismissed, and an optional 1 to 5 rating, once.

    Who answered comes from the verified token, never the body. Answering
    records the choice only: the change's terms and status do not move.
    """
    with _suggestion_errors(), _transaction(caller):
        return workflow.respond_to_suggestion(
            suggestion_id, body.response, _actor_id(caller), rating=body.rating
        )
