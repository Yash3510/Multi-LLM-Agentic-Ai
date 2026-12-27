import json
from importlib.resources import files

import pytest
from jsonschema import Draft202012Validator
from jsonschema.protocols import Validator
from pydantic import ValidationError

from fource.knowledge import ReaderResult

PAGE: dict[str, object] = {
    "number": 1,
    "width": 612,
    "height": 792.5,
    "textless": False,
    "image": None,
    "blocks": [],
}
BLOCK: dict[str, object] = {"kind": "text", "text": "Notes", "bbox": [72, 72, 540, 90.5]}
RENDER = {"mode": "render"}


def a_result(*pages: dict[str, object]) -> str:
    return json.dumps({"reader": "text", "version": "1", "pages": [PAGE | page for page in pages]})


def test_a_good_result_validates() -> None:
    row = {"kind": "row", "text": "a", "bbox": None}
    result = ReaderResult.model_validate_json(
        a_result({"blocks": [BLOCK]}, {"number": 3, "blocks": [row]})
    )
    assert [page.number for page in result.pages] == [1, 3]
    assert result.pages[0].blocks[0].bbox == (72, 72, 540, 90.5)
    ReaderResult.model_validate_json(a_result({"image": "page-1.png"}), context=RENDER)
    ReaderResult.model_validate_json(a_result({"number": 100_001}))  # one past the highest cap


@pytest.mark.parametrize(
    "pages",
    [
        [{"number": 0}],
        [{}, {}],
        [{"number": 2}, {"number": 1}],
        [{"width": -1}],
        [{"height": -1}],
        [{"width": float("nan")}],
        [{"blocks": [BLOCK | {"bbox": [0, 0, 1]}]}],
        [{"image": "page-1.png"}],  # nothing is rendered when reading
        [{"blocks": [BLOCK | {"text": "a\x00b"}]}],  # PostgreSQL takes no NUL in text
        [{"number": 100_002}],  # further past the highest page cap than one
    ],
)
def test_a_result_outside_the_contract_is_refused(pages: list[dict[str, object]]) -> None:
    with pytest.raises(ValidationError):
        ReaderResult.model_validate_json(a_result(*pages))


@pytest.mark.parametrize("field", ["reader", "version"])
def test_a_reader_name_the_tables_cannot_hold_is_refused(field: str) -> None:
    result: dict[str, object] = {"reader": "r" * 64, "version": "1" * 64, "pages": []}
    ReaderResult.model_validate_json(json.dumps(result))
    for value in ("x" * 65, "a\x00b"):
        with pytest.raises(ValidationError):
            ReaderResult.model_validate_json(json.dumps(result | {field: value}))


@pytest.mark.parametrize("name", ["a/p.png", "a\\p.png", "..", "p..png", "../p.png", "C:p.png", ""])
def test_an_image_name_holds_no_path(name: str) -> None:
    with pytest.raises(ValidationError):
        ReaderResult.model_validate_json(a_result({"image": name}), context=RENDER)


# The schema is the contract for a reader written apart from 4CE; the models are what checks an
# answer. Both must take and refuse the same results. (Rising page numbers, and images only when
# rendering, are beyond a schema.)
SCHEMA = json.loads(files("fource.knowledge").joinpath("pdf-pages.schema.json").read_text("utf-8"))


def validator() -> Validator:
    return Draft202012Validator(SCHEMA)


@pytest.mark.parametrize(
    ("page", "good"),
    [
        ({"blocks": [BLOCK, BLOCK | {"kind": "ocr", "bbox": None}]}, True),
        ({"number": 100_001, "width": 0, "textless": True, "image": "page-1.png"}, True),
        ({"number": 1.0}, True),  # an integer to a schema, however it is written
        ({"number": 1.5}, False),
        ({"number": "1"}, False),
        ({"number": True}, False),
        ({"number": 0}, False),
        ({"number": 100_002}, False),
        ({"width": -1}, False),
        ({"height": "792"}, False),
        ({"textless": None}, False),
        ({"image": "../page.png"}, False),
        ({"rotation": 90}, False),
        ({"blocks": [BLOCK | {"kind": "table"}]}, False),
        ({"blocks": [BLOCK | {"text": "a\x00b"}]}, False),
        ({"blocks": [BLOCK | {"bbox": [0, 0, 1]}]}, False),
        ({"blocks": [{"kind": "text", "text": "no box"}]}, False),
    ],
)
def test_the_schema_and_the_models_agree(page: dict[str, object], good: bool) -> None:
    result = a_result(page)
    assert (not list(validator().iter_errors(json.loads(result)))) == good
    try:
        ReaderResult.model_validate_json(result, context=RENDER)
    except ValidationError:
        assert not good
    else:
        assert good
