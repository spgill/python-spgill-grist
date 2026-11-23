# stdlib imports
import datetime
import enum
import typing

# vendor imports
import pydantic


class GristObjCode(enum.Enum):
    """
    Enum representing the type of Grist object codes that can be found in cell values.
    Most of these are not currently recognized/handled by this module.

    https://support.getgrist.com/code/modules/GristData/#cellvalue
    """

    List = "L"
    """List, e.g. ["L", "foo", "bar"] or ["L", 1, 2]"""

    LookUp = "l"
    """LookUp, as ["l", value, options]"""

    Dict = "O"
    """Dict, as ["O", {key: value, ...}]"""

    DateTimes = "D"
    """DateTimes, as ["D", timestamp, timezone], e.g. ["D", 1704945919, "UTC"]"""

    Date = "d"
    """Date, as ["d", timestamp], e.g. ["d", 1704844800]"""

    Censored = "C"
    """Censored, as ["C"]"""

    Reference = "R"
    """Reference, as ["R", table_id, row_id], e.g. ["R", "People", 17]"""

    ReferenceList = "r"
    """ReferenceList, as ["r", table_id, row_id_list], e.g. ["r", "People", [1,2]]"""

    Exception = "E"
    """Exception, as ["E", name, ...], e.g. ["E", "ValueError"]"""

    Pending = "P"
    """Pending, as ["P"]"""

    Unmarshallable = "U"
    """Unmarshallable, as ["U", text_representation]"""

    Version = "V"
    """Version, as ["V", version_obj]"""


type StringField = str
"""Grist "String" field type. Empty cells are represented as an empty string."""

type NumericField = typing.Optional[float]
"""Grist "Numeric" field type. Empty cells are `None`."""

type IntegerField = typing.Optional[int]
"""Grist "Integer" field type. Empty cells are `None`."""

type ToggleField = bool
"""Grist "Toggle" field type. Empty cells are the default value of `False`."""


def _serialize_date(
    value: typing.Optional[datetime.date],
) -> typing.Optional[int]:
    if value is None:
        return None

    # Convert the date back to a UTC epoch
    return int(
        datetime.datetime.combine(
            value, datetime.time.min, tzinfo=datetime.timezone.utc
        ).timestamp()
    )


type DateField = typing.Annotated[
    typing.Optional[datetime.date], pydantic.PlainSerializer(_serialize_date)
]
"""Grist "Date" field type. Empty cells are `None`."""


def _serialize_datetime(
    value: typing.Optional[datetime.datetime],
) -> typing.Optional[int]:
    if value is None:
        return None

    # Convert the date back to a UTC epoch
    return int(value.timestamp())


type DateTimeField = typing.Annotated[
    typing.Optional[datetime.datetime],
    pydantic.PlainSerializer(_serialize_datetime),
]
"""Grist "DateTime" field type. Empty cells are `None`."""


def _coerce_choice[T: str | enum.Enum](
    value: typing.Optional[T],
) -> typing.Optional[T]:
    if value == "":
        return None
    return value


def _serialize_choice[T: str | enum.Enum](
    value: typing.Optional[T],
    handler: pydantic.SerializerFunctionWrapHandler,
) -> str:
    # Process with the default pydantic serializer first
    pyd_value = handler(value)
    if pyd_value is None:
        return ""
    return pyd_value


type ChoiceField[T: str | enum.Enum = str] = typing.Annotated[
    typing.Optional[T],
    pydantic.BeforeValidator(_coerce_choice),
    pydantic.WrapSerializer(_serialize_choice),
]
"""Grist "Choice" field type. Empty cells are coerced to `None`."""


def _coerce_choice_list[T: str | enum.Enum](
    value: typing.Optional[list[T]], info: pydantic.ValidationInfo
) -> list[T]:
    if value is None:
        return []
    if (
        info.mode == "json"
        and value is not None
        and len(value) > 0
        and value[0] == GristObjCode.List.value
    ):
        return value[1:]
    return value


def _serialize_choice_list[T: str | enum.Enum](
    value: list[T],
    handler: pydantic.SerializerFunctionWrapHandler,
) -> typing.Optional[list[str]]:
    # Process with the default pydantic serializer first
    pyd_value: list[str] = handler(value)
    if len(pyd_value) == 0:
        return None
    return [GristObjCode.List.value] + pyd_value


type ChoiceListField[T: str | enum.Enum = str] = typing.Annotated[
    list[T],
    pydantic.BeforeValidator(_coerce_choice_list),
    pydantic.WrapSerializer(_serialize_choice_list),
]
"""Grist "Choice List" field type. Empty cells are coerced to an empty list `[]`."""


def _coerce_ref(value: typing.Optional[int]) -> typing.Optional[int]:
    if value == 0:
        return None
    return value


def _serialize_ref(
    value: typing.Optional[int],
) -> int:
    if value is None:
        return 0
    return value


type ReferenceField = typing.Annotated[
    typing.Optional[int],
    pydantic.BeforeValidator(_coerce_ref),
    pydantic.PlainSerializer(_serialize_ref),
]
"""Grist "Reference" field type. Empty cells are coerced to `None`."""


def _coerce_ref_list(
    value: typing.Optional[list[typing.Any]], info: pydantic.ValidationInfo
) -> list[int]:
    if value is None:
        return []
    if (
        info.mode == "json"
        and value is not None
        and len(value) > 0
        and value[0] == GristObjCode.List.value
    ):
        return value[1:]
    return value


def _serialize_ref_list(value: list[int]) -> typing.Optional[list[str | int]]:
    if len(value) == 0:
        return None
    return [GristObjCode.List.value] + value


type ReferenceListField = typing.Annotated[
    list[int],
    pydantic.BeforeValidator(_coerce_ref_list),
    pydantic.PlainSerializer(_serialize_ref_list),
]
"""Grist "Reference List" field type. Empty cells are coerced to an empty list `[]`."""

type AttachmentField = ReferenceListField
"""Grist "Attachment" field type. Empty cells are coerced to an empty list `[]`. (Alias of `ReferenceListField`)"""
