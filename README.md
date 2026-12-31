# InsightIQ

AI-powered business intelligence and natural-language analytics for a simulated D2C beauty and personal-care business. All generated business records are synthetic.

## Project status

The project is being built in milestones. See the [implementation plan](docs/implementation-plan.md) and [database documentation](docs/database.md).

## Quick start

PostgreSQL is the intended database. Copy `.env.example` to `.env` and set `DATABASE_URL`, then install `backend/requirements.txt` and run the seed command from `backend`: `python -m app.services.seed`. See [database setup](docs/database.md) for schema and seed details. The API and frontend run instructions will be added with their implementation milestones.

## License

Portfolio project. Add a license before redistributing.
