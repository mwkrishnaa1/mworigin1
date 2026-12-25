# Developer Test Store credential lifecycle

Test Store credentials are independent of seller, customer, and production app credentials. The raw
`mw_test_...` value is returned only when a store is created or reset; Mworigin stores only its
SHA-256 hash. Send the credential in `X-Test-Store-Key` when submitting a test log.

Credentials do **not** currently expire automatically. Treat them as secrets: keep them in a
developer-controlled secret store, do not commit them, include them in URLs, or put them in log
messages. Anyone possessing an active credential can write bounded log messages to its one Test
Store; it cannot read or mutate marketplace data.

Use **Reset** to rotate the credential immediately and clear that store's logs. The old credential
is rejected from the next request onward. **Suspend** immediately blocks log ingestion without
changing the credential; resuming permits that credential again unless it was rotated while
suspended. **Delete** permanently removes the store, its logs, and associated rate-limit counters;
all credentials for the deleted store are rejected. There is no credential-reveal endpoint.

Log ingestion is rate-limited per store to 30 requests per fixed Unix-minute
window by default. The counter is stored in the application database and incremented with an
atomic upsert, so all API instances sharing that database enforce the same limit. A throttled
request returns HTTP 429 and `Retry-After` seconds. Set
`TEST_STORE_LOG_REQUESTS_PER_MINUTE` to adjust the limit. Rate limiting follows the global
`RATE_LIMIT_ENABLED` setting.
