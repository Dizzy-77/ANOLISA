# Slice range validation

`run --slice` accepts `start:end`, `start:` and `:end` bounds with integer
values. Malformed values such as `0:abc`, `1:2:3`, `0:5.5`, or `:` now fail
during CLI validation with a clean `Invalid --slice` error before the
environment check or dataset loading, instead of raising a raw
`ValueError: invalid literal for int() with base 10: 'abc'` while filtering.

The same validation runs in `DatasetConfig`, so API callers reject malformed
slice bounds instead of hitting `ValueError` inside dataset filtering.
