"""Resume routes.

``/api/cv`` accepts an upload, extracts its text, and stores the resume. The
original file is removed once that row is stored. The other methods list,
read, replace, or delete that stored text for later analysis.
"""

import logging
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from aitos.api.deps import get_container, get_session
from aitos.api.errors import BadRequestError, NotFoundError
from aitos.api.presenters import RecordPresenter
from aitos.api.responses import error_responses
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import (
    CV,
    CVListItem,
    CVUpdateRequest,
    CVUploadResponse,
    OkResponse,
)
from aitos.container import ServiceContainer

logger = logging.getLogger(__name__)


class CVRouter(BaseRouter):
    """Upload, list, read, update, and delete resumes.

    Uploads are written under the uploads directory and extracted to plain text.
    The file is removed once the resume row is stored. Later routes read or
    change that stored text.
    """

    prefix = "/api/cv"
    tags = ["cv"]

    def __init__(self) -> None:
        self._presenter = RecordPresenter()
        super().__init__()

    def configure(self) -> None:
        """Register the resume routes."""
        self.add(
            "",
            self.list_cvs,
            methods=["GET"],
            response_model=list[CVListItem],
            responses=error_responses(500),
            summary="List CVs",
            operation_id="listCVs",
        )
        self.add(
            "",
            self.upload_cv,
            methods=["POST"],
            response_model=CVUploadResponse,
            responses=error_responses(400, 500),
            summary="Upload a CV",
            operation_id="uploadCV",
        )
        self.add(
            "/{id}",
            self.get_cv,
            methods=["GET"],
            response_model=CV,
            responses=error_responses(404, 500),
            summary="Retrieve a CV",
            operation_id="getCV",
        )
        self.add(
            "/{id}",
            self.update_cv,
            methods=["PUT"],
            response_model=OkResponse,
            responses=error_responses(400, 404, 500),
            summary="Update CV text",
            operation_id="updateCV",
        )
        self.add(
            "/{id}",
            self.delete_cv,
            methods=["DELETE"],
            response_model=OkResponse,
            responses=error_responses(404, 500),
            summary="Delete a CV",
            operation_id="deleteCV",
        )

    async def list_cvs(
        self,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> list[CVListItem]:
        """List the most recent resumes.

        Args:
            session: Database session for the resume repository.
            container: Services that open the repository.

        Returns:
            Recent resumes with filename, creation time, and a short text preview.
        """
        resumes = await container.resumes(session).list_recent()
        return [
            CVListItem(
                id=resume.id,
                filename=resume.filename,
                created_at=self._presenter.as_utc(resume.created_at),
                preview=resume.content[:200],
            )
            for resume in resumes
        ]

    async def upload_cv(
        self,
        file: UploadFile = File(...),
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> CVUploadResponse:
        """Store an uploaded resume and its extracted text.

        The file is saved under the uploads directory, then the extractor reads
        it. The file is removed after the resume row commits. Extraction
        failures propagate to the error handlers and leave the file in place.

        Args:
            file: Resume file from the multipart body.
            session: Database session for the new resume row.
            container: Services that extract text and store the resume.

        Returns:
            The new resume id, filename, and a preview of the extracted text.

        Raises:
            BadRequestError: The upload has no filename.
        """
        if not file.filename:
            raise BadRequestError("File is required")
        directory = container.settings.uploads_path
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / f"{uuid4().hex}{self._suffix(file.filename)}"
        destination.write_bytes(await file.read())
        content = (await container.extractor.extract(destination, file.filename)).strip()
        resume = await container.resumes(session).create(file.filename, content)
        await session.commit()
        _discard_upload(destination)
        return CVUploadResponse(id=resume.id, filename=resume.filename, preview=content[:500])

    async def get_cv(
        self,
        id: str,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> CV:
        """Return one stored resume.

        Args:
            id: Resume to read.
            session: Database session for the resume repository.
            container: Services that open the repository.

        Returns:
            The stored resume, including its text and creation time.

        Raises:
            NotFoundError: No resume exists for ``id``.
        """
        resume = await container.resumes(session).get(id)
        if resume is None:
            raise NotFoundError("CV not found")
        return CV(
            id=resume.id,
            filename=resume.filename,
            content=resume.content,
            text=resume.content,
            created_at=self._presenter.as_utc(resume.created_at),
        )

    async def update_cv(
        self,
        id: str,
        body: CVUpdateRequest,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> OkResponse:
        """Replace the stored text of one resume.

        Args:
            id: Resume to update.
            body: Replacement text for the resume.
            session: Database session for the resume repository.
            container: Services that open the repository.

        Returns:
            Confirmation that the text was replaced.

        Raises:
            NotFoundError: No resume exists for ``id``.
        """
        updated = await container.resumes(session).update_content(id, body.content)
        if updated is None:
            raise NotFoundError("CV not found")
        return OkResponse(ok=True)

    async def delete_cv(
        self,
        id: str,
        session: AsyncSession = Depends(get_session),
        container: ServiceContainer = Depends(get_container),
    ) -> OkResponse:
        """Delete one stored resume.

        Args:
            id: Resume to delete.
            session: Database session for the resume repository.
            container: Services that open the repository.

        Returns:
            Confirmation that the resume was deleted.

        Raises:
            NotFoundError: No resume exists for ``id``.
        """
        resume = await container.resumes(session).get(id)
        if resume is None:
            raise NotFoundError("CV not found")
        await container.resumes(session).delete(resume)
        return OkResponse(ok=True)

    @staticmethod
    def _suffix(filename: str) -> str:
        dot = filename.rfind(".")
        if dot == -1:
            return ""
        return filename[dot:]


def _discard_upload(path: Path) -> None:
    """Remove an uploaded file after its text has been stored.

    Args:
        path: File written for extraction. A missing file is ignored. Any other
            failure is logged and does not undo the stored resume.
    """
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Uploaded file %s could not be removed after it was stored.", path)
