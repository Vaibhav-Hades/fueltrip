# ADR 0003: Test-fixture isolation

Status: accepted (2026-12-15)

Every data table has `is_test_fixture`. Fixtures are loaded only by `fueltrip-pipelines seed-fixtures` /
the test suite, which refuse unless `FUELTRIP_ALLOW_TEST_FIXTURES=true`, `APP_ENV != production` and the target
database name ends in `_dev` or `_test`. Settings validation rejects fixtures in production. The API filters
fixture rows unless fixtures are enabled, and the UI shows a "Test data — not real" banner/badges whenever it
serves fixture data. Fixture routing/geocoding providers exist only for automated tests.
