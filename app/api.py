"""Программный интерфейс /api - контракт сервиса (см. README.md)."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from . import repo, storage
from .auth import authenticate, current_user
from .db import get_db
from .rules import IssueRefused

router = APIRouter(prefix="/api")


class LoginIn(BaseModel):
    login: str
    password: str


class IssueIn(BaseModel):
    reader_id: int
    copy_id: int


class ReturnIn(BaseModel):
    returned_on: date | None = None


@router.post("/login")
def login(body: LoginIn, request: Request, db=Depends(get_db)):
    user = authenticate(db, body.login, body.password)
    if user is None:
        raise HTTPException(status_code=401, detail="неверный логин или пароль")
    request.session["user"] = {"id": user["id"], "login": user["login"], "name": user["full_name"]}
    return request.session["user"]


@router.post("/logout", status_code=204)
def logout(request: Request):
    request.session.clear()
    return Response(status_code=204)


@router.get("/loans")
def loans(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    status: Literal["all", "active", "overdue", "returned"] = "all",
    reader: str | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    return repo.list_loans(db, page, size, status, reader)


@router.get("/loans/{loan_id}")
def loan(loan_id: int, user=Depends(current_user), db=Depends(get_db)):
    try:
        return repo.get_loan(db, loan_id)
    except repo.NotFound as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/loans", status_code=201)
def issue(body: IssueIn, user=Depends(current_user), db=Depends(get_db)):
    try:
        return repo.issue_loan(db, body.reader_id, body.copy_id, user["id"])
    except repo.NotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except IssueRefused as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/loans/{loan_id}/return")
def return_(loan_id: int, body: ReturnIn | None = None, user=Depends(current_user), db=Depends(get_db)):
    try:
        return repo.return_loan(db, loan_id, body.returned_on if body else None)
    except repo.NotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except IssueRefused as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/readers/{reader_id}")
def reader(
    reader_id: int,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user=Depends(current_user),
    db=Depends(get_db),
):
    try:
        return repo.get_reader(db, reader_id, page, size)
    except repo.NotFound as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/summary")
def summary(user=Depends(current_user), db=Depends(get_db)):
    return repo.summary(db)


@router.get("/books/{book_id}")
def book(book_id: int, user=Depends(current_user), db=Depends(get_db)):
    try:
        return repo.get_book(db, book_id)
    except repo.NotFound as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/files/{file_id}")
def download(file_id: int, user=Depends(current_user), db=Depends(get_db)):
    try:
        f = repo.get_file(db, file_id)
    except repo.NotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    if f["object_key"]:
        # файл в хранилище: отдаём перенаправление на подписанную ссылку
        return RedirectResponse(storage.link(f["object_key"]), status_code=302)
    return Response(bytes(f["content"]), media_type=f["content_type"],
                    headers={"Content-Disposition": f'inline; filename="{f["filename"]}"'})


@router.post("/books/{book_id}/files", status_code=201)
def upload(book_id: int, kind: Literal["cover", "scan"] = Form(...), file: UploadFile = File(...),
           user=Depends(current_user), db=Depends(get_db)):
    data = file.file.read()
    try:
        return repo.add_file(db, book_id, kind, file.filename or "file",
                             file.content_type or "application/octet-stream", data)
    except repo.NotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
