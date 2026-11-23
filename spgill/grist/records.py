# stdlib imports
import datetime

# vendor imports
import pydantic


class RecordFields(pydantic.BaseModel):
    """Superclass for defining the fields of a record."""

    pass


class _UnknownFields(RecordFields):
    """
    Subclass of `Fields` that passes through all raw JSON values for `fields`.

    Not recommended for general use.
    """

    model_config = pydantic.ConfigDict(extra="allow")


class Record[T: RecordFields](pydantic.BaseModel):
    """A single record with only fields (no ID, not hashable)."""

    fields: T


class OnlyID(pydantic.BaseModel):
    """A single record with only an ID (no fields)."""

    def __hash__(self) -> int:
        return self.id

    id: int


class RecordWithID[T: RecordFields](Record[T], OnlyID):
    """A single record with both ID and fields."""

    pass


class _RecordGETResponse[T: RecordFields](pydantic.BaseModel):
    records: list[RecordWithID[T]]


class _RecordPOSTPayload[T: RecordFields](pydantic.BaseModel):
    records: list[Record[T]]


class _RecordPOSTResponse(pydantic.BaseModel):
    records: list[OnlyID]


class AttachmentMetadata(RecordFields):
    fileName: str
    fileSize: int
    timeUploaded: datetime.datetime
