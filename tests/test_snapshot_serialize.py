from antibrowser.snapshot import (
    INTERESTING_ROLES,
    build_index,
    dedupe_nodes,
)


def test_interesting_roles_includes_common():
    for r in ["link", "button", "textbox", "combobox", "checkbox", "heading"]:
        assert r in INTERESTING_ROLES


def test_dedupe_keeps_first_of_same_role_name():
    nodes = [
        {"role": "link", "name": "Home"},
        {"role": "link", "name": "Home"},
        {"role": "link", "name": "About"},
    ]
    out = dedupe_nodes(nodes)
    assert len(out) == 2
    assert out[0]["name"] == "Home"
    assert out[1]["name"] == "About"


def test_build_index_assigns_sequential_indices():
    nodes = [
        {"role": "heading", "name": "Title", "level": 1},
        {"role": "link", "name": "Home"},
        {"role": "button", "name": "Submit"},
    ]
    text, idx_map = build_index(nodes)
    assert list(idx_map.keys()) == [1, 2, 3]
    assert idx_map[1]["role"] == "heading"
    assert idx_map[1]["name"] == "Title"
    assert idx_map[1]["level"] == 1


def test_build_index_text_format():
    nodes = [
        {"role": "heading", "name": "Products", "level": 1},
        {"role": "button", "name": "Buy"},
    ]
    text, _ = build_index(nodes)
    assert "[1]" in text
    assert "heading" in text
    assert '"Products"' in text
    assert "[2]" in text
    assert "button" in text
    assert '"Buy"' in text


def test_build_index_truncates_over_50():
    nodes = [{"role": "link", "name": f"L{i}"} for i in range(60)]
    text, idx_map = build_index(nodes)
    assert len(idx_map) == 50
    assert "more hidden" in text


def test_build_index_combobox_value():
    nodes = [
        {"role": "combobox", "name": "Qty", "value": "2"},
    ]
    text, idx_map = build_index(nodes)
    assert idx_map[1]["value"] == "2"
    assert "[value=2]" in text


def test_locator_key_uses_data_ab_idx():
    nodes = [{"role": "button", "name": "OK"}]
    _, idx_map = build_index(nodes)
    assert idx_map[1]["locator_key"] == "[data-ab-idx='1']"
