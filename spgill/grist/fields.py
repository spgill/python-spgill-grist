# stdlib imports
import datetime
import typing

# vendor imports
import pydantic


StringField = str
"""Grist "String" field type. Empty cells are represented as an empty string."""

NumericField = typing.Optional[float]
"""Grist "Numeric" field type. Empty cells are `None`."""

IntegerField = typing.Optional[int]
"""Grist "Integer" field type. Empty cells are `None`."""

ToggleField = bool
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


DateField = typing.Annotated[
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


DateTimeField = typing.Annotated[
    typing.Optional[datetime.datetime],
    pydantic.PlainSerializer(_serialize_datetime),
]
"""Grist "DateTime" field type. Empty cells are `None`."""


_StringLike = typing.TypeVar("_StringLike")
"""Any string-like type that Pydantic supports."""


def _coerce_choice(
    value: typing.Optional[_StringLike],
) -> typing.Optional[_StringLike]:
    if value == "":
        return None
    return value


def _serialize_choice(
    value: typing.Optional[_StringLike],
    handler: pydantic.SerializerFunctionWrapHandler,
) -> str:
    # Process with the default pydantic serializer first
    pyd_value = handler(value)
    if pyd_value is None:
        return ""
    return pyd_value


ChoiceField = typing.Annotated[
    typing.Optional[_StringLike],
    pydantic.BeforeValidator(_coerce_choice),
    pydantic.WrapSerializer(_serialize_choice),
]
"""Grist "Choice" field type. Empty cells are coerced to `None`."""


def _coerce_choice_list(
    value: typing.Optional[list[_StringLike]], info: pydantic.ValidationInfo
) -> list[_StringLike]:
    print("value", value, "info", info)
    if value is None:
        return []
    if value is not None and len(value) > 1 and value[0] == "L":
        return value[1:]
    return value


def _serialize_choice_list(
    value: list[_StringLike],
    handler: pydantic.SerializerFunctionWrapHandler,
) -> typing.Optional[list[str]]:
    # Process with the default pydantic serializer first
    pyd_value: list[str] = handler(value)
    if len(pyd_value) == 0:
        return None
    return ["L"] + pyd_value


ChoiceListField = typing.Annotated[
    list[_StringLike],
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


ReferenceField = typing.Annotated[
    typing.Optional[int],
    pydantic.BeforeValidator(_coerce_ref),
    pydantic.PlainSerializer(_serialize_ref),
]
"""Grist "Reference" field type. Empty cells are coerced to `None`."""


def _coerce_ref_list(
    value: typing.Optional[list[typing.Any]],
) -> list[int]:
    if value is None:
        return []
    if value is not None and len(value) > 1 and value[0] == "L":
        return value[1:]
    return value


def _serialize_ref_list(value: list[int]) -> typing.Optional[list[str | int]]:
    if len(value) == 0:
        return None
    return ["L"] + value


ReferenceListField = typing.Annotated[
    list[int],
    pydantic.BeforeValidator(_coerce_ref_list),
    pydantic.PlainSerializer(_serialize_ref_list),
]
"""Grist "Reference List" field type. Empty cells are coerced to an empty list `[]`."""

AttachmentField = ReferenceListField
"""Grist "Attachment" field type. Empty cells are coerced to an empty list `[]`. (Alias of `ReferenceListField`)"""
