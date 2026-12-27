import json

import pytest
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
    ],
)
def test_a_result_outside_the_contract_is_refused(pages: list[dict[str, object]]) -> None:
    with pytest.raises(ValidationError):
        ReaderResult.model_validate_json(a_result(*pages))


@pytest.mark.parametrize("name", ["a/p.png", "a\\p.png", "..", "p..png", "../p.png", "C:p.png", ""])
def test_an_image_name_holds_no_path(name: str) -> None:
    with pytest.raises(ValidationError):
        ReaderResult.model_validate_json(a_result({"image": name}), context=RENDER)
