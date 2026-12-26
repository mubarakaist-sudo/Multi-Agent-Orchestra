"""API routes for uploading files (PDF, DOCX, XLSX, CSV, text) and quick notes to MongoDB."""
import base64
import logging
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.api.deps import get_current_user
from app.db.mongodb import mongo_manager
from app.db.repositories.uploads import UploadRepository
from app.schemas.upload import NoteCreate, UploadResponse
from app.services.file_extractor import MAX_FILE_SIZE_BYTES, extract_text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/uploads", tags=["Uploads"])


def _to_response(doc: dict) -> UploadResponse:
    return UploadResponse(
        id=doc["_id"],
        filename=doc["filename"],
        content_type=doc["content_type"],
        source_type=doc["source_type"],
        size_bytes=doc["size_bytes"],
        char_count=doc["char_count"],
        truncated=doc.get("truncated", False),
        created_at=doc["created_at"],
    )


@router.post(
    "",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a File (PDF, Word, Excel, CSV, Text)",
)
async def upload_file(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    filename = (file.filename or "uploaded_file").strip()
    data = await file.read(MAX_FILE_SIZE_BYTES + 1)
    if len(data) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the 4 MB size limit.",
        )

    try:
        extracted_text, truncated = extract_text(filename, data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    repo = UploadRepository(db)
    doc = await repo.create(
        user_id=current_user["_id"],
        filename=filename,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(data),
        source_type="file",
        extracted_text=extracted_text,
        truncated=truncated,
        data_base64=base64.b64encode(data).decode("ascii"),
    )
    return _to_response(doc)


@router.post(
    "/note",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a Quick Text Note",
)
async def create_note(
    payload: NoteCreate,
    current_user: dict = Depends(get_current_user),
):
    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    repo = UploadRepository(db)
    encoded_size = len(payload.content.encode("utf-8"))
    doc = await repo.create(
        user_id=current_user["_id"],
        filename=payload.title,
        content_type="text/plain",
        size_bytes=encoded_size,
        source_type="note",
        extracted_text=payload.content,
        truncated=False,
    )
    return _to_response(doc)


@router.get("", response_model=list[UploadResponse], summary="List User Uploads")
async def list_uploads(
    limit: int = 50,
    current_user: dict = Depends(get_current_user),
):
    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    repo = UploadRepository(db)
    docs = await repo.list_for_user(current_user["_id"], limit=min(limit, 100))
    return [_to_response(d) for d in docs]


@router.get("/{upload_id}", summary="Get Upload Details and Extracted Text")
async def get_upload(
    upload_id: str,
    current_user: dict = Depends(get_current_user),
):
    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    repo = UploadRepository(db)
    doc = await repo.get_by_id(upload_id)
    if not doc or doc.get("user_id") != current_user["_id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload not found.")

    return {
        "id": doc["_id"],
        "filename": doc["filename"],
        "content_type": doc["content_type"],
        "source_type": doc["source_type"],
        "size_bytes": doc["size_bytes"],
        "char_count": doc["char_count"],
        "truncated": doc.get("truncated", False),
        "extracted_text": doc.get("extracted_text", ""),
        "created_at": doc["created_at"],
    }


@router.delete("/{upload_id}", summary="Delete Upload")
async def delete_upload(
    upload_id: str,
    current_user: dict = Depends(get_current_user),
):
    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    repo = UploadRepository(db)
    deleted = await repo.delete_for_user(upload_id, current_user["_id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload not found.")
    return {"message": "Upload deleted successfully."}


@router.post("/transcribe", summary="Transcribe Voice Audio via Gemini")
async def transcribe_audio(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """Cross-browser voice-to-text transcription using Gemini multimodal audio."""
    from google import genai
    from google.genai import types
    from app.core.config import settings

    data = await file.read(MAX_FILE_SIZE_BYTES + 1)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Audio file is empty.")
    if len(data) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Audio exceeds the 4 MB size limit.",
        )

    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Voice transcription service is not configured.",
        )

    mime_type = (file.content_type or "audio/webm").split(";")[0].strip()
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=[
                "Transcribe the spoken words accurately. Return only the transcription text, nothing else.",
                types.Part.from_bytes(data=data, mime_type=mime_type),
            ],
        )
        text = (response.text or "").strip()
        return {"text": text}
    except Exception as exc:
        logger.error("Audio transcription failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to transcribe audio. Please try again.",
        )
