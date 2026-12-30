from datetime import date, datetime, timedelta
from enum import Enum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.utils import local_date, utcnow


class DateKind(str, Enum):
    GOAL = "goal"
    REQUIREMENT = "requirement"


class TaskStatus(str, Enum):
    CURRENT = "current"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class NoteableType(str, Enum):
    MASTER_TASK = "master_task"
    LEARNING_TASK = "learning_task"
    OPPORTUNITY = "opportunity"
    NETWORK_CONTACT = "network_contact"


NOTEABLE_TYPES = {item.value for item in NoteableType}


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Settings(Base):
    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mission_statement: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )


class AdzunaSettings(Base):
    __tablename__ = "adzuna_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    search_what: Mapped[str] = mapped_column(String(255), nullable=False)
    search_what_and: Mapped[str] = mapped_column(String(255), nullable=False)
    search_what_or: Mapped[str] = mapped_column(String(255), nullable=False)
    salary_min: Mapped[int] = mapped_column(Integer, nullable=False)
    slc_where: Mapped[str] = mapped_column(String(255), nullable=False)
    slc_distance: Mapped[int] = mapped_column(Integer, nullable=False)
    va_where: Mapped[str] = mapped_column(String(255), nullable=False)
    va_distance: Mapped[int] = mapped_column(Integer, nullable=False)
    charlotte_where: Mapped[str] = mapped_column(String(255), nullable=False)
    charlotte_distance: Mapped[int] = mapped_column(Integer, nullable=False)
    results_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    stack_default: Mapped[str] = mapped_column(String(100), nullable=False)
    # Server-side Adzuna filters: what_exclude drops postings whose *full*
    # text contains any of these words; title_only requires all of these
    # words in the title. Both blank by default (no filtering).
    search_what_exclude: Mapped[str] = mapped_column(
        String(500), nullable=False, default="", server_default=""
    )
    search_title_only: Mapped[str] = mapped_column(
        String(255), nullable=False, default="", server_default=""
    )
    # Pages fetched per search bucket (50 results/page). Each page is one API hit.
    max_pages: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    # In-app posting rules (one entry per line; see app.services.posting_rules),
    # applied before storing and again when reading.
    title_exclude: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    company_blocklist: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    industry_exclude: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    title_stack_exclude: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    signal_terms: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    title_require: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )


class DailyPlan(Base):
    __tablename__ = "daily_plans"
    __table_args__ = (UniqueConstraint("plan_date", name="uq_daily_plans_plan_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_assigned_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    items: Mapped[list["DailyPlanItem"]] = relationship(
        back_populates="daily_plan",
        cascade="all, delete-orphan",
        order_by="DailyPlanItem.priority_order",
    )
    dismissals: Mapped[list["DailyPlanDismissal"]] = relationship(
        back_populates="daily_plan",
        cascade="all, delete-orphan",
    )


class DailyPlanDismissal(Base):
    """Source task intentionally removed from a plan day; blocks auto-assign for that day."""

    __tablename__ = "daily_plan_dismissals"
    __table_args__ = (
        UniqueConstraint("daily_plan_id", "master_task_id", name="uq_dismiss_plan_master"),
        UniqueConstraint("daily_plan_id", "learning_task_id", name="uq_dismiss_plan_learning"),
        CheckConstraint(
            "(master_task_id IS NOT NULL AND learning_task_id IS NULL) OR "
            "(master_task_id IS NULL AND learning_task_id IS NOT NULL)",
            name="ck_dismiss_single_source",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    daily_plan_id: Mapped[int] = mapped_column(
        ForeignKey("daily_plans.id", ondelete="CASCADE"), nullable=False
    )
    master_task_id: Mapped[int | None] = mapped_column(
        ForeignKey("master_tasks.id", ondelete="CASCADE"), nullable=True
    )
    learning_task_id: Mapped[int | None] = mapped_column(
        ForeignKey("learning_tasks.id", ondelete="CASCADE"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    daily_plan: Mapped["DailyPlan"] = relationship(back_populates="dismissals")


class DailyPlanItem(Base):
    __tablename__ = "daily_plan_items"
    __table_args__ = (
        UniqueConstraint("daily_plan_id", "master_task_id", name="uq_plan_master"),
        UniqueConstraint("daily_plan_id", "learning_task_id", name="uq_plan_learning"),
        CheckConstraint(
            "(master_task_id IS NOT NULL AND learning_task_id IS NULL) OR "
            "(master_task_id IS NULL AND learning_task_id IS NOT NULL)",
            name="ck_plan_item_single_source",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    daily_plan_id: Mapped[int] = mapped_column(ForeignKey("daily_plans.id"), nullable=False)
    priority_order: Mapped[int] = mapped_column(Integer, default=0)
    master_task_id: Mapped[int | None] = mapped_column(
        ForeignKey("master_tasks.id", ondelete="CASCADE"), nullable=True
    )
    learning_task_id: Mapped[int | None] = mapped_column(
        ForeignKey("learning_tasks.id", ondelete="CASCADE"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    daily_plan: Mapped["DailyPlan"] = relationship(back_populates="items")
    master_task: Mapped["MasterTask | None"] = relationship(back_populates="plan_items")
    learning_task: Mapped["LearningTask | None"] = relationship(back_populates="plan_items")

    @property
    def source_task(self) -> "MasterTask | LearningTask | None":
        return self.master_task or self.learning_task

    @property
    def title(self) -> str:
        source = self.source_task
        return source.task if source else ""

    @property
    def is_master(self) -> bool:
        return self.master_task_id is not None

    @property
    def is_learning(self) -> bool:
        return self.learning_task_id is not None

    @property
    def is_completed(self) -> bool:
        if self.master_task and self.master_task.is_recurring:
            return self.completed_at is not None
        source = self.source_task
        return bool(source and source.status == TaskStatus.COMPLETED.value)

    @property
    def is_recurring(self) -> bool:
        return bool(self.master_task and self.master_task.is_recurring)

    @property
    def date_kind(self) -> str:
        if self.master_task:
            return self.master_task.date_kind
        return DateKind.GOAL.value

    @property
    def target_date(self) -> date | None:
        source = self.source_task
        if not source:
            return None
        return getattr(source, "target_completion_date", None)


class MasterTask(Base):
    __tablename__ = "master_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task: Mapped[str] = mapped_column(String(500), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    target_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_kind: Mapped[str] = mapped_column(String(20), default=DateKind.GOAL.value)
    status: Mapped[str] = mapped_column(String(20), default=TaskStatus.CURRENT.value)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    plan_items: Mapped[list["DailyPlanItem"]] = relationship(back_populates="master_task")

    @property
    def recurrence_start_date(self) -> date | None:
        if self.target_completion_date:
            return self.target_completion_date
        return local_date(self.created_at) if self.created_at else None


class LearningTask(Base):
    __tablename__ = "learning_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task: Mapped[str] = mapped_column(String(500), nullable=False)
    resource: Mapped[str | None] = mapped_column(String(500), nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    target_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=TaskStatus.CURRENT.value)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    plan_items: Mapped[list["DailyPlanItem"]] = relationship(back_populates="learning_task")


class OpportunityLifecycle(str, Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class RemoteStatus(str, Enum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ON_SITE = "on_site"


class OpportunitySource(str, Enum):
    DIRECT = "direct"
    REFERRAL = "referral"
    RECRUITER = "recruiter"
    LINKEDIN = "linkedin"
    ROBERT_HALF = "robert_half"
    ADZUNA = "adzuna"
    HACKER_NEWS = "hacker_news"
    RUBY_ON_REMOTE = "ruby_on_remote"


class PipelineStage(str, Enum):
    NEW = "new"
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    FOLLOW_UP = "follow_up"
    OFFER = "offer"
    PASSED = "passed"
    CLOSED = "closed"


REMOTE_STATUS_LABELS = {
    RemoteStatus.REMOTE.value: "Remote",
    RemoteStatus.HYBRID.value: "Hybrid",
    RemoteStatus.ON_SITE.value: "On-site",
}

SOURCE_LABELS = {
    OpportunitySource.DIRECT.value: "Direct",
    OpportunitySource.REFERRAL.value: "Referral",
    OpportunitySource.RECRUITER.value: "Recruiter (external)",
    OpportunitySource.LINKEDIN.value: "LinkedIn",
    OpportunitySource.ROBERT_HALF.value: "Robert Half",
    OpportunitySource.ADZUNA.value: "Adzuna",
    OpportunitySource.HACKER_NEWS.value: "Hacker News",
    OpportunitySource.RUBY_ON_REMOTE.value: "RubyOnRemote",
}

PIPELINE_STAGE_LABELS = {
    PipelineStage.NEW.value: "New",
    PipelineStage.APPLIED.value: "Applied",
    PipelineStage.INTERVIEWING.value: "Interviewing",
    PipelineStage.FOLLOW_UP.value: "Follow Up",
    PipelineStage.OFFER.value: "Offer",
    PipelineStage.PASSED.value: "Passed",
    PipelineStage.CLOSED.value: "Closed",
}


class ContactMethod(str, Enum):
    EMAIL = "email"
    TEXT = "text"
    LINKEDIN = "linkedin"
    PHONE = "phone"
    IN_PERSON = "in_person"
    VIDEO = "video"
    OTHER = "other"


CONTACT_METHOD_LABELS = {
    ContactMethod.EMAIL.value: "Email",
    ContactMethod.TEXT.value: "Text",
    ContactMethod.LINKEDIN.value: "LinkedIn",
    ContactMethod.PHONE.value: "Phone",
    ContactMethod.IN_PERSON.value: "In person",
    ContactMethod.VIDEO.value: "Video",
    ContactMethod.OTHER.value: "Other",
}


class ContactStatus(str, Enum):
    ACTIVE = "active"
    CLOSED = "closed"


DEFAULT_CADENCE_DAYS = 14

CADENCE_CHOICES = [7, 14, 30, 90]

CADENCE_LABELS = {
    7: "Weekly",
    14: "Every 2 weeks",
    30: "Monthly",
    90: "Quarterly",
}


class Opportunity(Base):
    __tablename__ = "opportunities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    posting_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    connections: Mapped[str | None] = mapped_column(String(500), nullable=True)
    referred_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    location_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    remote_status: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    stack: Mapped[str | None] = mapped_column(String(200), nullable=True)
    mission_fit: Mapped[str | None] = mapped_column(String(100), nullable=True)
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    pipeline_stage: Mapped[str] = mapped_column(String(30), default=PipelineStage.NEW.value)
    lifecycle_status: Mapped[str] = mapped_column(
        String(20), default=OpportunityLifecycle.ACTIVE.value
    )
    highlight_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    applied_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    equity: Mapped[bool] = mapped_column(Boolean, default=False)
    collaboration_focused: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )

    @property
    def salary_display(self) -> str:
        if self.salary_min is None and self.salary_max is None:
            return "—"
        currency = self.salary_currency or "USD"

        def fmt(amount: int) -> str:
            if amount >= 1000:
                k = amount / 1000
                return f"${k:g}k" if k == int(k) else f"${k:.0f}k"
            return f"${amount:,}"

        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_min == self.salary_max:
                return f"{fmt(self.salary_min)} {currency}"
            return f"{fmt(self.salary_min)}–{fmt(self.salary_max)} {currency}"
        if self.salary_min is not None:
            return f"{fmt(self.salary_min)}+ {currency}"
        return f"Up to {fmt(self.salary_max)} {currency}"  # type: ignore[arg-type]

    @property
    def highlight_class(self) -> str:
        if self.highlight_rank == 1:
            return "highlight-gold"
        if self.highlight_rank == 2:
            return "highlight-silver"
        if self.highlight_rank == 3:
            return "highlight-bronze"
        return ""



class JobPostingSource(str, Enum):
    ADZUNA = "adzuna"
    RUBY_ON_REMOTE = "ruby_on_remote"
    MANUAL = "manual"


class JobPosting(Base):
    """A posting gathered from a job source, stored for triage and for
    ai-job-search to consume. Distinct from `Opportunity`, which is a posting
    the user has decided to pursue (`opportunity_id` links the two).

    `(source, source_id)` is the dedupe key: the Adzuna job id for Adzuna, the
    normalized URL for captured postings. `dedupe_key` (company|title) is a
    looser secondary key for spotting the same job reposted under a new id.
    """

    __tablename__ = "job_postings"
    __table_args__ = (
        UniqueConstraint("source", "source_id", name="uq_job_postings_source_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    source_id: Mapped[str] = mapped_column(String(1000), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    remote_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # Adzuna estimates salary when a posting states none; never present an
    # estimate as the employer's number.
    salary_is_predicted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("0")
    )
    contract_time: Mapped[str | None] = mapped_column(String(30), nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Adzuna's API truncates descriptions to ~500 characters.
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    # The employer's own posting URL, captured via the bookmarklet.
    posting_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    posting_url_captured_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Set at capture time from the employer's page: the work arrangement the
    # user confirmed (a RemoteStatus value; `remote_status` is only inferred
    # from Adzuna's text) and a short note.
    verified_remote_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    capture_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    dedupe_key: Mapped[str] = mapped_column(String(800), nullable=False, index=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # List of {bucket, query..., first_seen_at, last_seen_at}: which searches found it.
    search_hits: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    opened_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    opportunity_id: Mapped[int | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True
    )

    opportunity: Mapped["Opportunity | None"] = relationship()

    @property
    def salary_display(self) -> str:
        if self.salary_min is None and self.salary_max is None:
            return "—"
        shown = Opportunity(
            company="",
            salary_min=self.salary_min,
            salary_max=self.salary_max,
            salary_currency=self.salary_currency or "USD",
        ).salary_display
        return f"~{shown} (est.)" if self.salary_is_predicted else shown


class AdzunaFetch(Base):
    """One Adzuna refresh. `api_calls` feeds the quota guard, so it is
    recorded even when the fetch fails partway."""

    __tablename__ = "adzuna_fetches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, index=True)
    api_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    query_counts: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    received_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    settings_fingerprint: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Results the posting rules dropped before storing:
    # {rule: {"count": n, "samples": [{title, company, location, term}]}}.
    # `received_count` counts unique results before the rules ran.
    rejections: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    @property
    def rejected_count(self) -> int:
        return sum(entry.get("count", 0) for entry in (self.rejections or {}).values())

    @property
    def kept_count(self) -> int:
        return self.received_count - self.rejected_count


class NetworkContact(Base):
    """A person in the job-search network.

    One row per person, not per contact event. The follow-up date is derived
    (`next_touch_at`) rather than entered by hand — see `docs/PLANNING.md`.
    """

    __tablename__ = "network_contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    affiliation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    linkedin_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    opportunity_id: Mapped[int | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True
    )
    first_contact_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_contact_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_contact_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    cadence_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DEFAULT_CADENCE_DAYS, server_default=text("14")
    )
    next_touch_override: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=ContactStatus.ACTIVE.value, server_default="active"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )

    opportunity: Mapped["Opportunity | None"] = relationship("Opportunity", lazy="joined")

    @property
    def next_touch_at(self) -> date:
        """When this person is next due for contact.

        An explicit override wins; otherwise it is the last contact plus the
        cadence. Someone never contacted falls back to the day they were added,
        so they are due immediately and sort alongside overdue follow-ups
        without needing a special case.
        """
        if self.next_touch_override:
            return self.next_touch_override
        if self.last_contact_at:
            return self.last_contact_at + timedelta(days=self.cadence_days or DEFAULT_CADENCE_DAYS)
        return local_date(self.created_at or utcnow())

    @property
    def days_overdue(self) -> int:
        """Positive when overdue, 0 on the due day, negative when still quiet."""
        return (date.today() - self.next_touch_at).days

    @property
    def is_active(self) -> bool:
        """`status` is a Python-side column default applied at INSERT, so a
        freshly constructed contact still has None here. Treat that as active
        rather than silently reporting a new person as not due."""
        return (self.status or ContactStatus.ACTIVE.value) == ContactStatus.ACTIVE.value

    @property
    def is_due(self) -> bool:
        return self.is_active and self.days_overdue >= 0

    @property
    def is_never_contacted(self) -> bool:
        return self.last_contact_at is None

    @property
    def overdue_label(self) -> str:
        days = self.days_overdue
        if self.is_never_contacted:
            return "not yet contacted"
        if days > 0:
            return f"{days}d overdue"
        if days == 0:
            return "due today"
        return f"in {-days}d"


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (Index("ix_notes_noteable", "noteable_type", "noteable_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    noteable_type: Mapped[str] = mapped_column(String(50), nullable=False)
    noteable_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )


class UnemploymentContact(Base):
    """One work-search contact logged for a Utah DWS weekly claim.

    DWS asks for: (1) date of contact; (2) company name; (3) the company's
    address, phone, email, web link, *or* the person contacted (any one, kept
    in `contact_details`); (4) position title; (5) method of contact; and
    (6) results. Weeks run Sunday through Saturday and are named by their
    Saturday (`week_ending`), matching how DWS labels claim weeks.
    """

    __tablename__ = "unemployment_contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    week_ending: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    contact_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    company: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    contact_details: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    position_title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    method: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    result: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)
