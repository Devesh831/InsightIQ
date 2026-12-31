from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.ai.assistant import LLMUnavailable
from app.ai.service import answer_question, query_history
from app.db.session import engine

router = APIRouter(prefix="/api/assistant", tags=["AI data assistant"])


class AskRequest(BaseModel):
    question: str = Field(min_length=4, max_length=1_000)
    demo_mode: bool = False


@router.post("/query")
async def ask(request: AskRequest) -> dict[str, object]:
    question = request.question.strip()
    if len(question) < 4:
        raise HTTPException(status_code=422, detail="Please enter a business question with at least four characters.")
    try:
        return await answer_question(engine, question, request.demo_mode)
    except LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/history")
def history(limit: int = 20) -> dict[str, object]:
    return {"history": query_history(engine, max(1, min(limit, 50)))}
