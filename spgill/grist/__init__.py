# stdlib imports
import asyncio

# vendor imports
from furl import furl
import httpx
import pydantic


class Connection:
    """A connection to a Grist API server."""

    def __init__(
        self, base_url: str, /, headers: httpx._types.HeaderTypes = {}
    ):
        self._base_url = furl(base_url)
        self._headers = headers

    def _get_client(self):
        return httpx.AsyncClient(headers=self._headers)


class Fields(pydantic.BaseModel):
    """Superclass for record fields."""

    pass


class Record[T: Fields](pydantic.BaseModel):
    """A single record with only fields (no ID)."""

    fields: T


class OnlyID(pydantic.BaseModel):
    """A single record with only an ID (no fields)."""

    id: int


class RecordWithID[T: Fields](Record[T], OnlyID):
    """A single record with both ID and fields."""

    pass


class _RecordGETResponse[T: Fields](pydantic.BaseModel):
    records: list[RecordWithID[T]]


class _RecordPOSTPayload[T: Fields](pydantic.BaseModel):
    records: list[Record[T]]


class _RecordPOSTResponse(pydantic.BaseModel):
    records: list[OnlyID]


class Document:
    """A single document to perform record queries against."""

    def __init__(self, connection: Connection, document_id: str):
        self._connection = connection
        self._doc_id = document_id

    async def get_records[T: Fields](
        self,
        table_id: str,
        record_type: type[T],
        /,
        hidden: bool = False,
        limit: int = 0,
    ) -> list[RecordWithID[T]]:
        """Fetch a list of records from a table by ID."""

        # Construct the URL for the request
        url = (
            self._connection._base_url
            / "docs"
            / self._doc_id
            / "tables"
            / table_id
            / "records"
        ).add({"hidden": "true" if hidden else "false", "limit": limit})

        # Make the request and raise issue if encountered
        async with self._connection._get_client() as client:
            response = await client.get(url=str(url))
            response.raise_for_status()

        # Parse the response and return the list
        parsed = _RecordGETResponse[record_type].model_validate_json(
            response.read()
        )
        return parsed.records

    def get_records_blocking[T: Fields](
        self,
        table_id: str,
        record_type: type[T],
        /,
        hidden: bool = False,
        limit: int = 0,
    ) -> list[RecordWithID[T]]:
        """Convenience method for calling `Document.get_records` in a synchronous manner."""

        return asyncio.run(
            self.get_records(table_id, record_type, hidden=hidden, limit=limit)
        )

    async def insert_records[T: Fields](
        self, table_id: str, fields_list: list[T]
    ) -> list[RecordWithID[T]]:
        """
        Insert a list of fields into the given table as new records.

        Returns a list of the records with their new IDs in the same order.

        I.e.,
        ```
        r1 = [A, B, C]
        r2 = insert_records("123", r1)
        r2[0].fields == r1[0]
        ```
        """

        # Construct the URL for the request
        url = (
            self._connection._base_url
            / "docs"
            / self._doc_id
            / "tables"
            / table_id
            / "records"
        )

        # Construct the payload from all of the records provided
        payload = _RecordPOSTPayload(
            records=[Record(fields=f) for f in fields_list]
        ).model_dump_json()

        # Make the request and raise issue if encountered
        async with self._connection._get_client() as client:
            response = await client.post(
                url=str(url),
                content=payload,
                headers={"Content-Type": "application/json"},
            )
            response.raise_for_status()

        # Parse the response to receive the ID's of the inserted records
        record_ids = _RecordPOSTResponse.model_validate_json(
            response.read()
        ).records

        # Merge the fields with their newly inserted IDs and return it
        return [
            RecordWithID[type(fields)](id=record_ids[i].id, fields=fields)
            for i, fields in enumerate(fields_list)
        ]

    def insert_records_blocking[T: Fields](
        self, table_id: str, fields_list: list[T]
    ) -> list[RecordWithID[T]]:
        """Convenience method for calling `Document.insert_records` in a synchronous manner."""

        return asyncio.run(self.insert_records(table_id, fields_list))

    async def insert_one_record[T: Fields](
        self, table_id: str, fields: T
    ) -> RecordWithID[T]:
        """Convenience method for inserting just one record."""

        return (await self.insert_records(table_id, [fields]))[0]

    def insert_one_record_blocking[T: Fields](
        self, table_id: str, fields: T
    ) -> RecordWithID[T]:
        """Convenience method for calling `Document.insert_one_record` in a synchronous manner."""

        return asyncio.run(self.insert_one_record(table_id, fields))
