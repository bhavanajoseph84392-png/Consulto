from fastapi import FastAPI
from app.leads import router as leads_router
from app.invitations import router as invitations_router
from app.follow_ups import router as follow_ups_router
from app.follow_up_templates import router as follow_up_templates_router
from app.follow_up_settings import router as follow_up_settings_router
from app.replies import router as replies_router
from app.follow_up_sender import router as follow_up_sender_router
from app.do_not_email import router as do_not_email_router

app = FastAPI()

app.include_router(leads_router)
app.include_router(invitations_router)
app.include_router(follow_ups_router)
app.include_router(follow_up_templates_router)
app.include_router(follow_up_settings_router)
app.include_router(replies_router)
app.include_router(follow_up_sender_router)
app.include_router(do_not_email_router)


@app.get("/health")
def health():
    return {"status": "ok"}