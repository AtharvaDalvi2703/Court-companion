from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List
from datetime import date, datetime
import enum
from sqlalchemy import Column, JSON, Text

class CaseType(str, enum.Enum):
    s138 = "s138"
    consumer = "consumer"
    money_recovery = "money_recovery"
    tenancy = "tenancy"
    maintenance = "maintenance"
    rti = "rti"
    mact = "mact"
    family_13b = "family_13b"
    other = "other"

class UserRole(str, enum.Enum):
    complainant = "complainant"
    accused = "accused"
    petitioner = "petitioner"
    respondent = "respondent"
    plaintiff = "plaintiff"
    defendant = "defendant"
    applicant = "applicant"

class ProceduralStage(str, enum.Enum):
    pre_filing = "pre_filing"
    pleadings = "pleadings"
    evidence = "evidence"
    arguments = "arguments"
    judgment_reserved = "judgment_reserved"
    disposed = "disposed"

class CaseStatus(str, enum.Enum):
    active = "active"
    pre_case = "pre_case"
    archived = "archived"

class EventType(str, enum.Enum):
    filing = "filing"
    hearing = "hearing"
    order_received = "order_received"
    notice_received = "notice_received"
    document_filed = "document_filed"
    deadline_set = "deadline_set"
    handoff_triggered = "handoff_triggered"

class EventSource(str, enum.Enum):
    user_reported = "user_reported"
    document_derived = "document_derived"
    system_inferred = "system_inferred"

class AttachmentKind(str, enum.Enum):
    uploaded = "uploaded"
    generated = "generated"
    opposite_party = "opposite_party"

class CaseBase(SQLModel):
    case_title: str
    cnr_number: Optional[str] = None
    court_name: Optional[str] = None
    case_type: CaseType
    user_role: UserRole
    opposite_party_name: Optional[str] = None
    procedural_stage: ProceduralStage
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    next_hearing_date: Optional[date] = None
    next_hearing_purpose: Optional[str] = None
    key_facts: dict = Field(default_factory=dict, sa_column=Column(JSON))
    next_hearing_brief: Optional[str] = Field(default=None, sa_column=Column(Text))
    handoff_recommended: bool = Field(default=False)
    handoff_reason: Optional[str] = Field(default=None, sa_column=Column(Text))
    dlsa_contact: Optional[str] = Field(default=None, sa_column=Column(Text))
    user_notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    system_observations: Optional[str] = Field(default=None, sa_column=Column(Text))
    status: CaseStatus

class Case(CaseBase, table=True):
    __tablename__ = "cases"
    __table_args__ = {'extend_existing': True}
    case_id: str = Field(primary_key=True)

class EventBase(SQLModel):
    case_id: str = Field(foreign_key="cases.case_id")
    event_date: date
    event_type: EventType
    description: str = Field(sa_column=Column(Text))
    source: EventSource
    confirmed_by_user: bool = Field(default=False)

class Event(EventBase, table=True):
    __tablename__ = "events"
    __table_args__ = {'extend_existing': True}
    event_id: str = Field(primary_key=True)

class AttachmentBase(SQLModel):
    case_id: str = Field(foreign_key="cases.case_id")
    kind: AttachmentKind
    doc_type: str
    file_path: str
    parsed_text: str = Field(sa_column=Column(Text))
    system_explanation: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Attachment(AttachmentBase, table=True):
    __tablename__ = "attachments"
    __table_args__ = {'extend_existing': True}
    attachment_id: str = Field(primary_key=True)

class DeadlineBase(SQLModel):
    case_id: str = Field(foreign_key="cases.case_id")
    description: str = Field(sa_column=Column(Text))
    due_date: date
    source: str
    confirmed_by_user: bool = Field(default=False)

class Deadline(DeadlineBase, table=True):
    __tablename__ = "deadlines"
    __table_args__ = {'extend_existing': True}
    deadline_id: str = Field(primary_key=True)
