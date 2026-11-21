"""게시판 API. 조회는 누구나, 작성은 로그인 사용자, 수정/삭제는 작성자 본인만."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, Request, Response, status

from ..deps import CurrentUser, get_current_user
from ..errors import AppError
from ..logging_conf import log_event
from ..schemas import PostOut, PostPage, PostWrite, post_out, post_summary

router = APIRouter(prefix="/api/posts", tags=["posts"])


def _get_or_404(request: Request, post_id: int):
    row = request.app.state.db.get_post(post_id)
    if row is None:
        raise AppError(404, "POST_NOT_FOUND", "게시글을 찾을 수 없습니다.")
    return row


def _own_or_403(request: Request, post_id: int, user: CurrentUser):
    row = _get_or_404(request, post_id)
    if row["author_id"] != user.id:
        log_event("post_forbidden", logging.WARNING, user_id=user.id, post_id=post_id)
        raise AppError(403, "NOT_POST_OWNER", "본인이 작성한 게시글만 수정하거나 삭제할 수 있습니다.")
    return row


@router.get("", response_model=PostPage)
def list_posts(request: Request, page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=50)):
    rows, total = request.app.state.db.list_posts(size, (page - 1) * size)
    return PostPage(items=[post_summary(r) for r in rows], total=total, page=page, size=size)


@router.get("/{post_id}", response_model=PostOut)
def get_post(post_id: int, request: Request):
    return post_out(_get_or_404(request, post_id))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=PostOut)
def create_post(body: PostWrite, request: Request, response: Response, user: CurrentUser = Depends(get_current_user)):
    row = request.app.state.db.create_post(user.id, body.title, body.content)
    log_event("post_created", user_id=user.id, post_id=row["id"])
    response.headers["Location"] = f"/api/posts/{row['id']}"
    return post_out(row)


@router.put("/{post_id}", response_model=PostOut)
def update_post(post_id: int, body: PostWrite, request: Request, user: CurrentUser = Depends(get_current_user)):
    _own_or_403(request, post_id, user)
    row = request.app.state.db.update_post(post_id, body.title, body.content)
    log_event("post_updated", user_id=user.id, post_id=post_id)
    return post_out(row)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(post_id: int, request: Request, user: CurrentUser = Depends(get_current_user)):
    _own_or_403(request, post_id, user)
    request.app.state.db.delete_post(post_id)
    log_event("post_deleted", user_id=user.id, post_id=post_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
