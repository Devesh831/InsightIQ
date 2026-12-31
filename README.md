# InsightIQ

AI-powered business intelligence and natural-language analytics for a simulated D2C beauty and personal-care business. All generated business records are synthetic.

## Project status

The project is being built in milestones. See the [implementation plan](docs/implementation-plan.md) and [database documentation](docs/database.md).

## Quick start

PostgreSQL is the intended database. Copy `.env.example` to `.env` and set `DATABASE_URL`, then install `backend/requirements.txt` and run the seed command from `backend`: `python -m app.services.seed`. Start the API from `backend` with `uvicorn app.main:app --reload`. In a second terminal, run `cd frontend`, `npm install`, and `npm run dev`; set `VITE_API_URL` in `frontend/.env` if the API is not at its default address. See [database setup](docs/database.md) for schema and seed details.

## License

Portfolio project. Add a license before redistributing.
