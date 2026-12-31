# Natural-language analytics assistant

The assistant accepts a business question at `POST /api/assistant/query`. In normal mode it asks OpenAI for PostgreSQL SQL using a live SQLAlchemy schema summary and the metric definitions in `app/ai/assistant.py`. It then:

1. Parses exactly one statement with SQLGlot.
2. Allows only `SELECT`/`WITH ... SELECT` and the seven commerce tables.
3. Rejects write/DDL operations, cross-database references, wildcard result columns, unsafe functions, and customer contact/name fields.
4. Adds or clamps the result limit to 200 rows.
5. Executes inside a PostgreSQL `READ ONLY` transaction with a five-second statement timeout. SQLite test/dev execution has a five-second progress-handler deadline.
6. Returns actual result rows and an optional chart hint; the UI renders the SQL, checks, results, chart, explanation, and query history.

OpenAI is called through a backend-only HTTP client. Set `OPENAI_API_KEY` and optionally `OPENAI_MODEL` in the environment; no key is sent to the browser. If the key is absent, the API returns a direct setup message. If the explanation request is unavailable after SQL has executed, the service returns a result-based summary and marks its source.

`demo_mode: true` selects only a small, explicit set of predefined SQL templates. It runs the same SQL validator and actual database query. The response is labeled `demo_template` and its summary is deterministic; no LLM call occurs. Unsupported questions receive a message listing supported demo categories.

Every run writes a `query_logs` record with question, SQL, mode, status, row count, timestamp, and error summary. Result values are not stored in query history. Set `AI_DATABASE_URL` to a dedicated PostgreSQL role separate from the ETL/application `DATABASE_URL`. Grant it `SELECT` on the seven commerce tables plus `SELECT` and `INSERT` on the pre-created `query_logs` table. It does not need write access to commerce tables. The AI query itself also runs in an explicit PostgreSQL read-only transaction; the SQL validator remains an additional application control. The ETL/API pipeline uses `DATABASE_URL` for data loading.
