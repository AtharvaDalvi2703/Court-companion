import uuid
from datetime import datetime, timedelta, date
from sqlmodel import SQLModel, create_engine, Session, select
from typing import Optional, List, Dict, Any

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import SQLITE_PATH
from src.models.case import Case, Event, Attachment, Deadline

def get_engine():
    """Return SQLModel engine."""
    sqlite_url = f"sqlite:///{SQLITE_PATH}"
    return create_engine(sqlite_url, echo=False)

def init_db():
    """Create tables if not exist. Called on app start."""
    engine = get_engine()
    SQLModel.metadata.create_all(engine)

def create_case(case_data: dict, status: str = "active") -> str:
    """Returns case_id."""
    engine = get_engine()
    case_id = str(uuid.uuid4())
    case_data["case_id"] = case_id
    case_data["status"] = status
    
    with Session(engine) as session:
        case = Case(**case_data)
        session.add(case)
        session.commit()
        return case_id

def get_case(case_id: str) -> Optional[dict]:
    engine = get_engine()
    with Session(engine) as session:
        case = session.get(Case, case_id)
        if case:
            return case.model_dump()
        return None

def list_cases(status: str = "active") -> List[dict]:
    engine = get_engine()
    with Session(engine) as session:
        statement = select(Case).where(Case.status == status)
        results = session.exec(statement)
        return [case.model_dump() for case in results]

def update_case(case_id: str, fields: dict) -> None:
    engine = get_engine()
    with Session(engine) as session:
        case = session.get(Case, case_id)
        if case:
            for key, value in fields.items():
                setattr(case, key, value)
            case.last_updated = datetime.utcnow()
            session.add(case)
            session.commit()

def add_event(case_id: str, event_data: dict) -> str:
    engine = get_engine()
    event_id = str(uuid.uuid4())
    event_data["event_id"] = event_id
    event_data["case_id"] = case_id
    
    with Session(engine) as session:
        event = Event(**event_data)
        session.add(event)
        session.commit()
        return event_id

def add_attachment(case_id: str, attachment_data: dict) -> str:
    engine = get_engine()
    attachment_id = str(uuid.uuid4())
    attachment_data["attachment_id"] = attachment_id
    attachment_data["case_id"] = case_id
    
    with Session(engine) as session:
        attachment = Attachment(**attachment_data)
        session.add(attachment)
        session.commit()
        return attachment_id

def add_deadline(case_id: str, deadline_data: dict) -> str:
    engine = get_engine()
    deadline_id = str(uuid.uuid4())
    deadline_data["deadline_id"] = deadline_id
    deadline_data["case_id"] = case_id
    
    with Session(engine) as session:
        deadline = Deadline(**deadline_data)
        session.add(deadline)
        session.commit()
        return deadline_id

def list_upcoming(within_hours: int = 48) -> List[dict]:
    """For home view — returns list of {case_id, title, kind: 'hearing'|'deadline', date, description}."""
    engine = get_engine()
    upcoming = []
    
    now = datetime.now().date()
    end_date = now + timedelta(hours=within_hours)
    
    with Session(engine) as session:
        # Hearings
        statement_cases = select(Case).where(Case.next_hearing_date >= now, Case.next_hearing_date <= end_date)
        cases = session.exec(statement_cases)
        for case in cases:
            upcoming.append({
                "case_id": case.case_id,
                "title": case.case_title,
                "kind": "hearing",
                "date": case.next_hearing_date,
                "description": case.next_hearing_purpose or "Hearing"
            })
            
        # Deadlines
        statement_deadlines = select(Deadline, Case.case_title).join(Case).where(Deadline.due_date >= now, Deadline.due_date <= end_date)
        deadlines_results = session.exec(statement_deadlines)
        for deadline, title in deadlines_results:
            upcoming.append({
                "case_id": deadline.case_id,
                "title": title,
                "kind": "deadline",
                "date": deadline.due_date,
                "description": deadline.description
            })
            
    # Sort by date
    upcoming.sort(key=lambda x: x["date"])
    return upcoming
