from fastapi import APIRouter
from fastapi.responses import JSONResponse

from dtos.validate_questions_dto import ValidateQuestionDTO
from services.questions_services import validate_answers

router = APIRouter(prefix="/questions", tags=["Questions"])

@router.post(
    "/validate",
    responses={
        404: {"description": "The server doesn't have the answers (tests) of this problem"},
        422: {"description": "The code didn't compile: `{error: <compiler output>}`"},
        503: {"description": "Too many submissions being judged, try again"},
    },
)
def validate_question(submission: ValidateQuestionDTO):
    """
    Compiles and runs the code against every test of the problem.

    Returns `{data: {user_code, total_subtasks, correct_subtasks, subtasks, max_time, max_memory}}`.
    Each subtask has `{total_tests, correct_tests, tests}` and each test has
    `{input, correct_output, user_output, success, error, time, memory}`
    (`time` in seconds, `memory` in MB).

    `success` codes:
    - 0: Wrong Answer
    - 1: Accepted
    - 2: TLE (Time Limit Exceeded)
    - 3: MLE (Memory Limit Exceeded)
    - 4: RTE (Runtime Error)

    Declared as a plain `def` (not `async def`): FastAPI runs it in a thread,
    so judging doesn't block the other requests.
    """
    body, status = validate_answers(submission)
    return JSONResponse(body, status_code=status)
