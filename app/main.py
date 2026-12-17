from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from app.crypto import require_token_key
from app.integrations import router as integrations_router
from app.leads import router as leads_router
from app.invitations import router as invitations_router
from app.follow_ups import router as follow_ups_router
from app.follow_up_templates import router as follow_up_templates_router
from app.follow_up_settings import router as follow_up_settings_router
from app.replies import router as replies_router
from app.follow_up_sender import router as follow_up_sender_router
from app.do_not_email import router as do_not_email_router
from app.meetings import router as meetings_router
from app.scope import router as scope_router
from app.estimates import router as estimates_router
from app.proposals import router as proposals_router
from app.approvals import router as approvals_router
from app.lessons import router as lessons_router
from app.invoices import router as invoices_router
from app.sheets import router as sheets_router
from app.pm_connector import router as pm_router

require_token_key()

app = FastAPI()

app.include_router(integrations_router)
app.include_router(leads_router)
app.include_router(invitations_router)
app.include_router(follow_ups_router)
app.include_router(follow_up_templates_router)
app.include_router(follow_up_settings_router)
app.include_router(replies_router)
app.include_router(follow_up_sender_router)
app.include_router(do_not_email_router)
app.include_router(meetings_router)
app.include_router(scope_router)
app.include_router(estimates_router)
app.include_router(proposals_router)
app.include_router(approvals_router)
app.include_router(lessons_router)
app.include_router(invoices_router)
app.include_router(sheets_router)
app.include_router(pm_router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
@app.get("/ui")
def frontend_ui():
    return FileResponse(Path(__file__).resolve().parent.parent / "frontend" / "index.html")