CREATE OR REPLACE FUNCTION hex_to_int64(input VARCHAR(MAX))
RETURNS BIGINT
STABLE
AS $$
    import ctypes
    try:
        n = int(str(input), 16)
        return ctypes.c_int64(n).value
    except Exception:
        return None
$$ LANGUAGE plpythonu;
