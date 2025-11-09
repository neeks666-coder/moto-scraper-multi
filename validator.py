from jsonschema import Draft202012Validator
def validate_record(record: dict, schema: dict) -> list[str]:
    v = Draft202012Validator(schema)
    return [f"{'/'.join(map(str,e.path))}: {e.message}" for e in v.iter_errors(record)]
