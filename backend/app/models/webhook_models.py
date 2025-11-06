from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class WebhookEventType(str, Enum):
    """Supported webhook event types"""
    GITHUB_PR_MERGED = "github.pr.merged"
    GITHUB_PR_OPENED = "github.pr.opened"
    GITHUB_PR_UPDATED = "github.pr.updated"
    JIRA_ISSUE_CREATED = "jira.issue.created"
    JIRA_ISSUE_UPDATED = "jira.issue.updated"
    JIRA_ISSUE_RESOLVED = "jira.issue.resolved"

class GitHubUser(BaseModel):
    """GitHub user information"""
    login: str
    id: int
    avatar_url: str
    html_url: str

class GitHubRepository(BaseModel):
    """GitHub repository information"""
    id: int
    name: str
    full_name: str
    html_url: str
    clone_url: str
    default_branch: str

class GitHubPullRequest(BaseModel):
    """GitHub pull request information"""
    id: int
    number: int
    title: str
    body: Optional[str] = None
    state: str
    merged: bool
    mergeable: Optional[bool] = None
    head: Dict[str, Any]  # Contains branch info
    base: Dict[str, Any]  # Contains target branch info
    user: GitHubUser
    created_at: datetime
    updated_at: datetime
    merged_at: Optional[datetime] = None

class GitHubWebhookPayload(BaseModel):
    """GitHub webhook payload"""
    action: str
    pull_request: Optional[GitHubPullRequest] = None
    repository: Optional[GitHubRepository] = None
    sender: Optional[GitHubUser] = None

class JiraIssue(BaseModel):
    """JIRA issue information"""
    id: str
    key: str
    self: Optional[str] = None
    fields: Optional[Dict[str, Any]] = None
    # Legacy fields for backward compatibility
    summary: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    issue_type: Optional[str] = None
    priority: Optional[str] = None
    assignee: Optional[str] = None
    reporter: Optional[str] = None
    created: Optional[datetime] = None
    updated: Optional[datetime] = None
    resolution: Optional[str] = None

class JiraWebhookPayload(BaseModel):
    """JIRA webhook payload"""
    webhookEvent: str
    timestamp: Optional[int] = None
    issue: Optional[JiraIssue] = None
    user: Optional[Dict[str, Any]] = None
    changelog: Optional[Dict[str, Any]] = None
    # Additional fields that might be present
    issue_event_type_name: Optional[str] = None
    subtask: Optional[bool] = None
    comment: Optional[Dict[str, Any]] = None
    attachment: Optional[Dict[str, Any]] = None
    worklog: Optional[Dict[str, Any]] = None
    # Allow additional fields
    class Config:
        extra = "allow"

class WebhookResponse(BaseModel):
    """Standard webhook response"""
    success: bool
    message: str
    event_type: Optional[WebhookEventType] = None
    processed_at: datetime = Field(default_factory=datetime.now)

class ChangeAnalysis(BaseModel):
    """Analysis of changes from webhook"""
    source: str  # "github" or "jira"
    event_type: str
    repository_url: Optional[str] = None
    issue_key: Optional[str] = None
    pr_number: Optional[int] = None
    title: str
    description: Optional[str] = None
    changes_summary: str
    affected_apis: List[str] = []
    error_codes: List[str] = []
    keywords: List[str] = []
    priority: str = "medium"  # low, medium, high
    requires_documentation_update: bool = True
