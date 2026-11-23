# stdlib imports
import json
import typing

# vendor imports
from furl import furl
import httpx
import pydantic

# local imports
from . import records

FilterValues = str | int | float | bool | None

# Could be _vastly_ improved by a "KeyOf" typing like TypeScript has, as
# discribed in this discussion/proposal:
# https://github.com/python/typing/discussions/1412
FilterType = dict[str, list[FilterValues]]


def _serialize_filter_arg(filter_arg: FilterType) -> str:
    return json.dumps(filter_arg)


class SortOptions(typing.TypedDict, total=False):
    order: typing.Literal[-1, 1]
    choice_order: bool
    natural_sort: bool
    empty_first: bool


SortType = dict[str, typing.Literal[-1, 1] | SortOptions]


def _serialize_sort_arg(sort_arg: SortType) -> str:
    """Serialize the sort argument data struct into a query param string."""
    column_list: list[str] = []

    for name, options in sort_arg.items():
        col: str

        # If the option is just an int, we do the name with or without a "-"
        if isinstance(options, int):
            if options < 0:
                col = f"-{name}"
            else:
                col = name

        # Else, we build it up from the options dict
        else:
            if options.get("order", 1) < 0:
                col = f"-{name}"
            else:
                col = name

            if options.get("choice_order", False):
                col += ":choiceOrder"

            if options.get("natural_sort", False):
                col += ":naturalSort"

            if options.get("empty_first", False):
                col += ":emptyFirst"

        column_list.append(col)

    return ",".join(column_list)


class Connection:
    """A connection to a Grist API server."""

    def __init__(
        self,
        base_url: str,
        /,
        headers: httpx._types.HeaderTypes = {},
    ):
        self._base_url = furl(base_url)
        self._headers = headers

        self._client = httpx.AsyncClient(headers=self._headers)

    async def close(self):
        """Close this connection to the API server."""
        await self._client.aclose()

    def document(self, document_id: str):
        """Get a `Document` class attached to this connection."""
        return Document(self, document_id)


class Document:
    """A single document in a Grist instance."""

    def __init__(self, connection: Connection, document_id: str):
        self._connection = connection
        self.document_id = document_id

    def replace_connection(self, connection: Connection):
        """
        Replace the connection object used by this document and all child objects.

        Make sure to close the old connection object!
        """
        self._connection = connection

    def table[T: records.RecordFields](
        self, table_id: str, fields_type: type[T]
    ) -> "Table[T]":
        """Return a `Table` instance attached to this document and connection."""
        return Table(self, table_id, fields_type)

    async def get_tables(self) -> list["Table[records._UnknownFields]"]:
        """
        Fetch a list of all tables defined in the document.

        Unfortunately, because there's no way to identify the `fields_type` for
        tables fetched anonymously from the API, each `Table` will be
        subscripted to the `_UnknownFields` type for their field parsing.
        """
        # Construct the URL for the request
        url = self._connection._base_url / "docs" / self.document_id / "tables"

        # Make the request and raise issue if encountered
        response = await self._connection._client.get(url=str(url))
        response.raise_for_status()

        # Parse the response and return table objects
        data = response.json()
        tables: list[Table] = []
        for entry in data.get("tables", []):
            if id := entry.get("id", None):
                tables.append(Table(self, id, records._UnknownFields))

        return tables

    async def get_attachments(
        self,
        /,
        limit: int = 0,
        filter: typing.Optional[FilterType] = None,
        sort: typing.Optional[SortType] = None,
    ) -> list[records.RecordWithID[records.AttachmentMetadata]]:
        """
        Get a list of all attachments currently in the document along with metadata.

        May include attachments that are not currently referenced in any table,
        if they have not yet been cleaned up.
        """
        query_params: dict[str, str] = {
            "limit": str(limit),
        }

        if filter is not None:
            query_params["filter"] = _serialize_filter_arg(filter)

        if sort is not None:
            query_params["sort"] = _serialize_sort_arg(sort)

        # Construct the URL for the request
        url = (
            self._connection._base_url
            / "docs"
            / self.document_id
            / "attachments"
        ).add(query_params=query_params)

        # Make the request and raise issue if encountered
        response = await self._connection._client.get(url=str(url))
        response.raise_for_status()

        # Parse the response and return the list
        parsed = records._RecordGETResponse[
            records.AttachmentMetadata
        ].model_validate_json(response.read())
        return parsed.records

    async def get_attachment(
        self, attachment_id: int
    ) -> records.AttachmentMetadata:
        """Fetch the metadata of a single attachment, by ID."""
        # Construct the URL for the request
        url = (
            self._connection._base_url
            / "docs"
            / self.document_id
            / "attachments"
            / str(attachment_id)
        )

        # Make the request and raise issue if encountered
        response = await self._connection._client.get(url=str(url))
        response.raise_for_status()

        # Parse the response and return the list
        return records.AttachmentMetadata.model_validate_json(response.read())

    async def download_attachment(
        self, attachment_id: int, file: typing.BinaryIO
    ) -> None:
        """Download the contents of an attachment, by ID."""
        # Construct the URL for the request
        url = (
            self._connection._base_url
            / "docs"
            / self.document_id
            / "attachments"
            / str(attachment_id)
            / "download"
        )

        # Stream the response into the file object
        async with self._connection._client.stream(
            method="GET", url=str(url)
        ) as response:
            async for chunk in response.aiter_bytes():
                file.write(chunk)

    async def download_attachments_archive(
        self, format: typing.Literal["zip", "tar"], file: typing.BinaryIO
    ) -> None:
        """
        Download the contents of all attachments in the document as an archive.

        Caution: This may take a long time and use a lot of bandwidth!
        """
        # Construct the URL for the request
        url = (
            self._connection._base_url
            / "docs"
            / self.document_id
            / "attachments"
            / "archive"
        ).add(query_params={"format": format})

        # Stream the response into the file object
        async with self._connection._client.stream(
            method="GET", url=str(url)
        ) as response:
            async for chunk in response.aiter_bytes():
                file.write(chunk)


class Table[T: records.RecordFields]:
    """A single table in a Grist document."""

    def __init__(
        self,
        document: Document,
        table_id: str,
        fields_type: type[T],
    ) -> None:
        self.document = document
        self.table_id = table_id

        # Store the field type and create a re-usable adapter
        self._fields_adapter = pydantic.TypeAdapter(
            records._RecordGETResponse[fields_type]
        )

    async def get_records(
        self,
        /,
        hidden: bool = False,
        limit: int = 0,
        filter: typing.Optional[FilterType] = None,
        sort: typing.Optional[SortType] = None,
    ) -> list[records.RecordWithID[T]]:
        """Fetch a list of records from a table by ID."""

        query_params: dict[str, str] = {
            "hidden": "true" if hidden else "false",
            "limit": str(limit),
        }

        if filter is not None:
            query_params["filter"] = _serialize_filter_arg(filter)

        if sort is not None:
            query_params["sort"] = _serialize_sort_arg(sort)

        # Construct the URL for the request
        url = (
            self.document._connection._base_url
            / "docs"
            / self.document.document_id
            / "tables"
            / self.table_id
            / "records"
        ).add(query_params=query_params)

        # Make the request and raise issue if encountered
        response = await self.document._connection._client.get(url=str(url))
        response.raise_for_status()

        # Parse the response and return the list
        parsed = self._fields_adapter.validate_json(response.read())
        return parsed.records

    async def get_record(
        self,
        id: int,
        /,
        hidden: bool = False,
    ) -> typing.Optional[records.RecordWithID[T]]:
        """Get a single record by its ID."""
        # Perform a regular query with a filter
        recs = await self.get_records(
            hidden=hidden,
            limit=1,
            filter={
                "id": [
                    id,
                ]
            },
        )

        # If nothing is found, return None
        if not recs:
            return None
        return recs[0]

    async def insert_records(
        self, fields_list: list[T]
    ) -> list[records.RecordWithID[T]]:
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
            self.document._connection._base_url
            / "docs"
            / self.document.document_id
            / "tables"
            / self.table_id
            / "records"
        )

        # Construct the payload from all of the records provided
        payload = records._RecordPOSTPayload(
            records=[records.Record(fields=f) for f in fields_list]
        ).model_dump_json()

        # Make the request and raise issue if encountered
        response = await self.document._connection._client.post(
            url=str(url),
            content=payload,
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()

        # Parse the response to receive the ID's of the inserted records
        record_ids = records._RecordPOSTResponse.model_validate_json(
            response.read()
        ).records

        # Merge the fields with their newly inserted IDs and return it
        return [
            records.RecordWithID[type(fields)](
                id=record_ids[i].id, fields=fields
            )
            for i, fields in enumerate(fields_list)
        ]

    async def insert_one_record(self, fields: T) -> records.RecordWithID[T]:
        """Convenience method for inserting just one record."""

        return (await self.insert_records([fields]))[0]

    async def modify_records(
        self, records_list: list[records.RecordWithID[T]]
    ) -> None:
        """Update one or more records in place, by ID."""
        # Construct the URL for the request
        url = (
            self.document._connection._base_url
            / "docs"
            / self.document.document_id
            / "tables"
            / self.table_id
            / "records"
        )

        # Construct the payload from all of the records provided
        payload = records._RecordGETResponse(
            records=records_list
        ).model_dump_json()

        # Make the PATCH request and raise issue if encountered
        response = await self.document._connection._client.patch(
            url=str(url),
            content=payload,
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()

    async def modify_one_record(self, record: records.RecordWithID[T]) -> None:
        """Convenience method for modifying just one record."""

        return await self.modify_records([record])
