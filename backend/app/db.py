import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True, hide_parameters=True)


def session():
    with Session(engine) as db, db.begin():
        yield db


def scope(db: Session, user: str, org: str = ""):
    db.execute(
        text("select set_config('rf.user',:u,true),set_config('rf.org',:o,true)"), {"u": user, "o": org}
    )
