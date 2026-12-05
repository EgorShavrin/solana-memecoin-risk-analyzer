from app.contract_codegen import render_interface, ts_type


def test_primitive_and_nullable_types():
    assert ts_type({"type": "integer"}) == "number"
    assert ts_type({"type": "string"}) == "string"
    assert ts_type({"anyOf": [{"type": "number"}, {"type": "null"}]}) == "number | null"


def test_refs_arrays_and_literals():
    assert ts_type({"$ref": "#/$defs/DriverOut"}) == "DriverOut"
    assert ts_type({"type": "array", "items": {"$ref": "#/$defs/DriverOut"}}) == "DriverOut[]"
    assert ts_type({"enum": ["BUY", "AVOID"], "type": "string"}) == '"BUY" | "AVOID"'
    assert ts_type({"type": "array", "items": {"enum": ["a", "b"]}}) == '("a" | "b")[]'
    assert ts_type({}) == "unknown"


def test_optional_fields_and_docs():
    schema = {
        "properties": {
            "price": {"type": "number", "description": "Price in USD"},
            "rate": {"type": "number", "default": 7.0},
        },
        "required": ["price"],
    }
    out = render_interface("Req", schema)
    assert "export interface Req {" in out
    assert "  /** Price in USD */\n  price: number;" in out
    assert "  rate?: number;" in out
